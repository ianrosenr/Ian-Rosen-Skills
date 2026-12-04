# T-27: Postgres platform in the homelab
chunk: 2 (info-collector) | test_cmd: `true` | implementme: 1.7.0
issue: #16

> - [ ] T-27: Postgres platform in the homelab (repo: ianrosenr/homelab): install the CloudNativePG operator. | done: the operator pod runs, and a test `Cluster` starts (D-21) (folders: homelab clusters/home/infra/)

## Change
Flux installs the CloudNativePG operator.

## Done when
- Given the merge, when Flux applies it, then the operator pod runs in `cnpg-system`.
- Given the operator runs, when you apply a test `Cluster` over ssh, then it reaches "Cluster in healthy state".

## Questions
- none
