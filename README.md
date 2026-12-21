# devsecops-platform

![CI](https://github.com/MdAmine05/devsecops-platform/actions/workflows/ci.yml/badge.svg)

A hybrid DevSecOps platform (local K3s + Azure AKS) built around a small
file-scanning service. The app is deliberately simple. The project is about
the platform around it: CI/CD, security scanning, GitOps, observability and
infrastructure as code.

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
files, and a Traefik Ingress for `app.local`.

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

kubectl apply -f deploy/base/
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

## Status

- [x] Containerized app (API, worker, Postgres) with Docker Compose
- [x] CI: image build on every push
- [x] CI: Trivy vulnerability scan (blocks on fixable CRITICAL)
- [x] CI: SBOM artifact (CycloneDX)
- [x] CI: scanned image pushed to private GHCR, tagged with commit SHA
- [x] CI: pytest suite runs before the build
- [x] Local K3s deployment: API, worker, Postgres with persistent volume, Traefik Ingress
- [x] Secrets kept out of Git (created in the cluster)
- [ ] ArgoCD (GitOps)
- [ ] Prometheus + Grafana, Sealed Secrets, NetworkPolicies
- [ ] Azure AKS via Terraform, Key Vault
- [ ] Architecture diagrams, report, demo video

## Known limitations

This is a learning project. Known gaps, tracked openly:

- Containers run as root and Flask runs with `debug=True`
- No upload size limit
- Placeholder password (`changeme`) in `docker-compose.yml` (local use only)
- The worker polls the database instead of using a queue
- The worker has no per-scan error handling, so one bad file can stall it
- The Parquet export rewrites the whole file each time
- The Postgres image uses a floating tag (`postgres:16`)
- Kubernetes Secrets are base64, not encrypted (Sealed Secrets planned)
