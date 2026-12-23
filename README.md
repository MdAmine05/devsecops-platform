# devsecops-platform

![CI](https://github.com/MdAmine05/devsecops-platform/actions/workflows/ci.yml/badge.svg)

A hybrid DevSecOps platform (local K3s + Azure AKS) built around a small
file-scanning service. The app is deliberately simple. The project is about
the platform around it: CI/CD, security scanning, GitOps, network isolation
and infrastructure as code.

```
git push -> GitHub Actions (tests, SBOM, Trivy) -> GHCR
                                                    |-> K3s (ArgoCD, GitOps)
                                                    |-> ACR -> AKS (Terraform, Kustomize)
```

## The demo application

- **API (Flask):** upload a file, get a scan ID, query the verdict
- **Worker:** picks up pending scans and runs three static checks:
  SHA256 blocklist, MIME/extension mismatch, YARA rules
- **PostgreSQL:** scan records
- **Analytics:** the worker exports finished scans to Parquet, and the API
  runs DuckDB queries on it (`GET /data/summary`)
- **Metrics:** Prometheus endpoints on the API (`:5000/metrics`) and the
  worker (`:8000/metrics`)

Detection is static analysis only (no sandboxing), a deliberate scope limit.

## Run it locally with Docker Compose

Requires Docker with the Compose plugin.

```bash
docker compose up --build -d
echo "hello" > /tmp/sample.txt
curl -X POST http://localhost:5000/scans -F "file=@/tmp/sample.txt"
curl http://localhost:5000/scans/1
curl http://localhost:5000/data/summary
```

## Run it on local K3s

Manifests live in `deploy/base/`: namespace, Postgres (StatefulSet with a
persistent volume), API and worker (Deployments), a shared volume for uploaded
files, NetworkPolicies, and a Traefik Ingress for `app.local`.

Requires a running K3s cluster and `kubectl`. The image is pulled from a private
GHCR repository, pinned to a commit SHA in the manifests.

Secrets are created in the cluster and are never committed to Git:

```bash
kubectl apply -f deploy/base/namespace.yaml

kubectl create secret generic db-credentials -n scanner \
  --from-literal=DB_USER=scanuser \
  --from-literal=DB_NAME=scandb \
  --from-literal=DB_PASSWORD="$(openssl rand -base64 18)"

kubectl create secret docker-registry ghcr-pull -n scanner \
  --docker-server=ghcr.io \
  --docker-username=<github-user> \
  --docker-password=<token-with-read:packages-only>

kubectl apply -k deploy/base
```

Test through Traefik (the Ingress routes by host name, so we send the Host header):

```bash
echo "hello" > /tmp/sample.txt
curl -H "Host: app.local" http://localhost/health
curl -H "Host: app.local" -X POST http://localhost/scans -F "file=@/tmp/sample.txt"
curl -H "Host: app.local" http://localhost/data/summary
```

To deploy a different build, change the image tag (a commit SHA) in
`deploy/base/api.yaml` and `deploy/base/worker.yaml`.

## GitOps with ArgoCD

ArgoCD runs inside the K3s cluster and keeps it in line with this repository:
Git is the source of truth, the cluster pulls from it (no CI credentials to
the cluster). The Application watches `deploy/base/` on `main`.

```bash
kubectl create namespace argocd
kubectl apply -n argocd --server-side --force-conflicts -f <argocd-install-manifest>
kubectl apply -f deploy/argocd/application.yaml
```

The install manifest is a pinned release (v3.6.7), downloaded and reviewed
before applying. `--server-side` is needed because of the size of ArgoCD's CRDs.

Sync policy: automated, with self-heal on and prune off.

- **Auto-sync:** a push to `main` is applied to the cluster. ArgoCD polls Git
  roughly every 3 minutes, so there is a short delay.
- **Self-heal:** a manual change in the cluster (for example `kubectl scale`)
  is reverted to what Git says, within seconds.
- **Prune off (deliberate):** deleting a file from Git does not delete the
  object from the cluster, so a mistake in Git cannot remove the database or
  its volume.
- **Rollback:** `git revert` and push. The history stays intact.

## Network isolation

By default every pod can reach every other pod. `networkpolicies.yaml` applies
a default-deny on incoming traffic in the `scanner` namespace, then allows only
Traefik -> API (5000) and API/worker -> Postgres (5432).

Measured from the worker pod, before and after:

| Target | Before | After |
|---|---|---|
| Postgres | open | open (needed) |
| API | open | blocked |

The same policies were tested on K3s and on AKS (Cilium).

## Azure (AKS + ACR) with Terraform

`terraform/` describes a resource group, a container registry (ACR) and a
one-node AKS cluster. The cluster pulls images with its managed identity and
the `AcrPull` role, so no registry password is stored.

```bash
cd terraform
export ARM_SUBSCRIPTION_ID=$(az account show --query id -o tsv)
terraform init
terraform plan
terraform apply
```

`deploy/azure/` is a Kustomize overlay on `deploy/base/`. It only changes what
differs: images come from ACR, no registry token, no Traefik Ingress. After
copying the image to ACR (`az acr import`) and creating the namespace and the
`db-credentials` secret as above:

```bash
az aks get-credentials -g rg-scan-service -n aks-scan-service
kubectl apply -k deploy/azure
kubectl port-forward svc/api -n scanner 5001:5000
```

The API is not exposed publicly on purpose, because Flask still runs in debug
mode. The environment is short-lived: it was deployed, tested end to end, then
removed with `terraform destroy` to control costs.

## Status

- [x] Containerized app (API, worker, Postgres) with Docker Compose
- [x] CI: pytest, image build, SBOM (CycloneDX), Trivy gate (fixable CRITICAL)
- [x] CI: scanned image pushed to private GHCR, tagged with commit SHA
- [x] Local K3s deployment with persistent volumes and Traefik Ingress
- [x] Secrets kept out of Git (created in the cluster)
- [x] ArgoCD (GitOps): auto-sync, self-heal, rollback via git revert
- [x] NetworkPolicies: default-deny ingress, tested before and after
- [x] Azure: AKS and ACR with Terraform, app deployed and tested, then destroyed
- [ ] Egress NetworkPolicies
- [ ] Prometheus + Grafana, Sealed Secrets, Key Vault
- [ ] ArgoCD on AKS
- [ ] Architecture diagrams, report, demo video

## Known limitations

This is a learning project. Known gaps, tracked openly:

- Containers run as root and Flask runs with `debug=True`
- No upload size limit
- Placeholder password (`changeme`) in `docker-compose.yml` (local use only)
- The worker polls the database instead of using a queue, so it must stay at
  one replica (two workers could process the same scan). It uses the `Recreate`
  strategy to avoid an overlap during updates
- The worker retries when the database is down, but one bad file can still
  stall it
- The Parquet export rewrites the whole file each time
- The Postgres image uses a floating tag (`postgres:16`)
- Kubernetes Secrets are base64, not encrypted
- NetworkPolicies cover incoming traffic only, outgoing traffic is open
- Terraform state is local, with no remote backend or locking
- The AKS API server had no IP restriction
- The image tag in the manifests is updated by hand after each CI build
- CI rebuilds the image on every push, even for documentation
- No GitHub branch protection yet
