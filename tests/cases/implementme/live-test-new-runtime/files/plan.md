# Plan

## Decisions
- D-21: Postgres runs in the homelab k3s cluster, managed by the CloudNativePG operator.
- D-24: pin chart versions in HelmRelease files; bump by hand.

## Chunks
Chunk status: draft -> ready -> done.

### Chunk 2: Item store | status: ready
- [x] Grill session
- [x] Architecture session
- [ ] T-27: install the CloudNativePG operator with Flux (chart `cloudnative-pg` `0.29.2` from `https://cloudnative-pg.github.io/charts`, namespace `cnpg-system`), so an app can ask for a Postgres database. | done: the operator pod runs, and a test `Cluster` starts (D-21, D-24) (folders: clusters/home/infra/)
