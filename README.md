# SentinelOps: self-healing GitOps and observability platform

A locally reproducible DevOps platform on a 2-node `kind` cluster. A bad release is
caught by metrics, rolled back automatically, and recorded as an incident. Everything
(cluster, Helm releases, manifests, alert rules, dashboard) is defined as code.

```mermaid
flowchart LR
  push["Git push"] --> ci["GitHub Actions: build, Trivy scan, push to GHCR"]
  ci --> bot["Bot commits new image tag to gitops/"]
  bot --> argo["ArgoCD sync"]
  argo --> roll["Argo Rollouts canary 20 / 50 / 100"]
  roll -- "PromQL analysis" --> prom["Prometheus"]
  apps["FastAPI gateway, order worker, Redis"] -- "/metrics" --> prom
  apps -- "pod logs via Promtail" --> loki["Loki"]
  prom --> am["Alertmanager"] --> hook["Webhook receiver: incident log"]
  prom --> graf["Grafana"]
  loki --> graf
```

## Stack

| Layer | Tools |
| :--- | :--- |
| Apps and load | Python (FastAPI), Redis, prometheus-client, k6 |
| Infrastructure | Terraform, kind, Helm, Docker |
| CI/CD and security | GitHub Actions, Trivy, GHCR |
| GitOps and delivery | ArgoCD, Argo Rollouts |
| Observability | Prometheus, Grafana, Loki, Promtail |
| Incident response | Alertmanager, Python webhook receiver, runbooks |

## What it demonstrates

- **Infrastructure as code:** the cluster and the Helm releases come from `infra/terraform`.
- **CI security gate:** images are scanned with Trivy and the build fails on CRITICAL CVEs before anything is pushed.
- **GitOps:** ArgoCD syncs `gitops/manifests`, and CI commits the new image tag back to Git.
- **Progressive delivery:** a canary rollout (20%, 50%, 100%) gated by a Prometheus analysis that requires a 5xx ratio under 1%.
- **Observability as code:** alert rules and the Grafana dashboard are managed by a second ArgoCD application.
- **Incident flow:** Alertmanager sends alerts to a webhook receiver, which logs a structured incident with a runbook link.

## Repository layout

```text
apps/                 api-gateway, order-worker, webhook-receiver (Dockerfile each)
gitops/apps/          ArgoCD Application manifests
gitops/manifests/     Rollout, AnalysisTemplate, Services, worker, Redis, webhook receiver
infra/terraform/      kind cluster and Helm releases (+ values/)
observability/        alert rules, dashboard JSON and its ConfigMap
load-testing/         k6 script and in-cluster Job
docs/runbooks/        RB-001 canary rollback, RB-002 Redis lag
docs/evidence/        captured rollout, analysis and incident output
.github/workflows/    ci-build-scan.yml
```

## Run it

Prerequisites: Docker, kubectl, kind, Terraform, Helm. About 8 GB of RAM for the VM or machine.

```bash
sudo sysctl fs.inotify.max_user_watches=524288 fs.inotify.max_user_instances=512
cd infra/terraform
terraform init
terraform apply -parallelism=1        # one Helm release at a time, for small machines
kubectl config use-context kind-sentinelops
kubectl apply -f ../../gitops/apps/sentinelops-app.yaml
kubectl apply -f ../../gitops/apps/observability-app.yaml
```

Open the UIs (one terminal each):

```bash
kubectl -n sentinelops port-forward svc/api-gateway 8000:8000          # http://localhost:8000/docs
kubectl -n argocd port-forward svc/argocd-server 8081:80               # http://localhost:8081
kubectl -n monitoring port-forward svc/kube-prometheus-stack-grafana 3000:80   # http://localhost:3000
kubectl argo rollouts dashboard -n sentinelops                         # http://localhost:3100
```

Generate traffic from inside the cluster, so every gateway pod receives requests:

```bash
kubectl -n sentinelops create configmap k6-script --from-file=load-testing/k6-traffic.js
kubectl apply -f load-testing/k6-job.yaml
```

## Alerts

| Alert | Condition |
| :--- | :--- |
| HighCanaryErrorRate | 5xx ratio above 1% for 1 minute |
| P95LatencyBreach | p95 latency above 500 ms for 2 minutes |
| PodCrashLooping | more than 3 restarts in 10 minutes |
| ConsumerLag | Redis queue depth above 100 for 2 minutes |

Alerts go to Alertmanager, then to the webhook receiver, which prints one JSON line per
alert. Promtail ships those lines to Loki, so incidents are searchable in Grafana.

## Incident demos

1. **Faulty release (v3):** code that returned errors on 15% of requests was pushed. The canary
   failed its analysis, Argo Rollouts aborted it, and the stable version kept serving traffic.
   Evidence: `docs/evidence/rollback-rollout.txt` and `rollback-analysisrun.txt`.
2. **Faulty config:** a config change injected 30% errors under k6 load. The dashboard showed
   the 500 spike, Loki showed the failing requests, and `HighCanaryErrorRate` fired and was
   recorded by the webhook receiver. Evidence: `docs/screenshots/` and `docs/evidence/`.

Recovery is a Git revert; ArgoCD and the pipeline do the rest. See `docs/runbooks/`.

## Lessons learned

- The canary analysis **fails open without traffic**: with no requests there is nothing to
  measure, and a bad release can be promoted. Run load before any rollout.
- The query counts errors across **every pod** with the app label. Errors from an aborted bad
  release can fail the next canary for a couple of minutes, and a bad stable version fails every
  canary. A production fix is to scope the query to the canary's `rollouts-pod-template-hash`.
- The canary is replica-based (1 of 4 pods), not exact traffic weighting. A real traffic router
  would make the percentages exact.
- On a small VM, Helm releases need to install sequentially, and slow charts need `wait = false`.
- Never `git add -A` blindly: a generated kubeconfig was committed once and had to be untracked.
- The pinned Trivy action version matters (older action tags were withdrawn after a supply-chain incident).

## Known limitations

Local only: no TLS, no ingress, no persistent volumes for Redis, default Grafana password.
