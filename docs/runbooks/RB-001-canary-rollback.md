# RB-001: Canary rollback (HighCanaryErrorRate)

## Symptom
- Alert `HighCanaryErrorRate`: api-gateway 5xx ratio above 1% for 1 minute.
- Argo Rollout `api-gateway` is `Degraded`; its AnalysisRun is `Failed`.

## Automatic behaviour
Argo Rollouts aborts the canary and keeps all traffic on the stable ReplicaSet.
No manual rollback is needed to restore service.

## Verify
    kubectl argo rollouts get rollout api-gateway -n sentinelops
    kubectl -n sentinelops get analysisrun
    kubectl -n sentinelops logs deploy/webhook-receiver --tail=5

Confirm the stable ReplicaSet is `Healthy` with all pods ready.

## Investigate
- Grafana, Loki: `{namespace="sentinelops", app="api-gateway"} |= "500"`
- Grafana, Prometheus: `sum(rate(http_requests_total{app="api-gateway"}[2m])) by (status)`
- Compare the failing commit with the last good one.

## Recover (GitOps)
1. Revert the faulty application commit (not the bot's tag bump):
       git revert --no-edit <sha>
       git push
2. CI rebuilds, the bot bumps the image tag, ArgoCD syncs, a new canary runs.
3. If the first canary fails on stale error data, wait a few minutes and run:
       kubectl argo rollouts retry rollout api-gateway -n sentinelops

## Post-incident
Record the failing commit, time to detect, time to recover, and the root cause.
