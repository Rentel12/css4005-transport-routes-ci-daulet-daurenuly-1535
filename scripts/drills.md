# Evidence runbook

## Pod kill
`kubectl -n transport-routes delete pod -l app=transport-routes`

## Node drain
`kubectl cordon NODE && kubectl drain NODE --ignore-daemonsets --delete-emptydir-data`

## Zone drill
Stop or drain all nodes in zone `us-east-1a`, wait for pods to reschedule in `us-east-1b`, and run:
`curl http://ALB_DNS/readyz`

## Rollback
`kubectl -n transport-routes rollout undo deployment/transport-routes`
`kubectl -n transport-routes rollout status deployment/transport-routes`
