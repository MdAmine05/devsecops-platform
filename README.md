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

## Run it locally

Requires Docker with the Compose plugin.

```bash
docker compose up --build -d
echo "hello" > /tmp/sample.txt
curl -X POST http://localhost:5000/scans -F "file=@/tmp/sample.txt"
curl http://localhost:5000/scans/1
curl http://localhost:5000/data/summary
```

## Status

- [x] Containerized app (API, worker, Postgres) with Docker Compose
- [x] CI: image build on every push
- [x] CI: Trivy vulnerability scan (blocks on fixable CRITICAL)
- [x] CI: SBOM artifact (CycloneDX)
- [x] CI: scanned image pushed to private GHCR, tagged with commit SHA
- [x] CI: pytest suite runs before the build
- [ ] Local K3s + ArgoCD (GitOps)
- [ ] Prometheus + Grafana, Sealed Secrets, NetworkPolicies
- [ ] Azure AKS via Terraform, Key Vault
- [ ] Architecture diagrams, report, demo video
