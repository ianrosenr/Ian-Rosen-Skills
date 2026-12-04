# AGENTS.md

## Layout
- `clusters/home/infra/`: Flux HelmRepository + HelmRelease files, one per platform part.
- `PLAN.md`: build log, one numbered step per change.

## Cluster access
`ssh homeserver 'export KUBECONFIG=~/.kube/config; kubectl ...'`. `helm` is installed on homeserver. Node: Ubuntu 26.04, k3s, AppArmor on.
