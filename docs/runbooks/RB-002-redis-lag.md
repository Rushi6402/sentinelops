# RB-002: Redis queue lag (ConsumerLag)

## Symptom
- Alert `ConsumerLag`: `redis_queue_depth` above 100 for 2 minutes.

## Check
    kubectl -n sentinelops get pods -l app=order-worker
    kubectl -n sentinelops logs deploy/order-worker --tail=20
    kubectl -n sentinelops exec deploy/redis -- redis-cli llen orders

## Mitigate
- Worker down or crash-looping: inspect logs, then `kubectl -n sentinelops rollout restart deploy/order-worker`.
- Worker healthy but slow: raise `replicas` in `gitops/manifests/deployment-worker.yaml` and push (ArgoCD syncs).
- Redis down: `kubectl -n sentinelops rollout restart deploy/redis` (queued orders are lost, so no persistence is configured).

## Verify
`redis_queue_depth` returns to 0 and the alert resolves.
