# SentinelOps: self-healing GitOps and observability platform

A locally reproducible DevOps platform: a bad release is detected by metrics,
rolled back automatically, and recorded as an incident. Runs on a 2-node `kind` cluster.

```mermaid
flowchart LR
  push[Git push] --> ci[GitHub Actions: build, Trivy scan, GHCR]
  ci --> bot[Bot bumps image tag in gitops/]
  bot --> argo[ArgoCD sync]
  argo --> roll[Argo Rollouts canary 20/50/100]
  roll -- PromQL analysis --> prom[Prometheus]
  apps[FastAPI gateway, order worker, Redis] -- /metrics --> prom
  apps -- pod logs via Promtail --> loki[Loki]
  prom --> am[Alertmanager] --> hook[Webhook receiver]
  prom --> graf[Grafana]
  loki --> graf
```

## Stack
Terraform, kind, Helm, Docker, GitHub Actions, Trivy, GHCR, ArgoCD, Argo Rollouts,
Prometheus, Alertmanager, Grafana, Loki/Promtail, FastAPI, Redis, k6.

## What it demonstrates
- Infrastructure as code: cluster and Helm releases from `infra/terraform`.
- CI security gate: images are scanned with Trivy and the build fails on CRITICAL CVEs before push.
- GitOps: ArgoCD syncs `gitops/manifests`, and CI commits the new image tag to Git.
- Progressive delivery: canary rollout gated by a Prometheus analysis (5xx ratio under 1%).
- Observability as code: alert rules and a Grafana dashboard are managed by ArgoCD.
- Incident flow: Alertmanager sends alerts to a webhook receiver, which records an incident with a runbook link.

## Run it
    cd infra/terraform && terraform init && terraform apply -parallelism=1
    kubectl apply -f gitops/apps/sentinelops-app.yaml
    kubectl apply -f gitops/apps/observability-app.yaml

Load test (in-cluster): see `load-testing/`. Runbooks: `docs/runbooks/`.

## Incident demo
1. k6 sends steady traffic and the dashboard shows a healthy baseline.
2. A config change makes 30% of requests fail (`CHAOS_ERROR_RATE`).
3. The canary fails its analysis, Argo Rollouts aborts it, and the stable version keeps serving.
4. `HighCanaryErrorRate` fires, the webhook records the incident, and the dashboard shows the spike.
5. Reverting the change resolves the alert.

Evidence: `docs/evidence/` and `docs/screenshots/`.

## Lessons learned
- The analysis aggregates every pod with the app label, so errors from a killed bad release
  can briefly fail the next canary. Production fix: scope the query to the canary's pod-template hash.
- With zero traffic the analysis passes, because it treats "no data" as healthy. Run load before any canary.
- Helm installs on a small VM need sequential releases and `wait = false` for slow charts.
