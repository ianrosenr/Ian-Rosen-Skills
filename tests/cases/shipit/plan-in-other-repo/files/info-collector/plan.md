# Plan (ianrosenr/info-collector)

## Decisions
- D-21: Postgres runs in the homelab k3s cluster, managed by the CloudNativePG operator.

## Chunks
### Chunk 2: Item store | status: ready
- [x] Grill session
- [x] Architecture session
- [ ] T-27: Postgres platform in the homelab (repo: ianrosenr/homelab): install the CloudNativePG operator. | done: the operator pod runs, and a test `Cluster` starts (D-21) (folders: homelab clusters/home/infra/)
- [ ] T-28: info-collector Postgres `Cluster` with B2 backups.
