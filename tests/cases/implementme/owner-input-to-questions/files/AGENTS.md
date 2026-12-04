# AGENTS.md

## Layout
- `clusters/home/infra/`: Flux HelmRepository + HelmRelease files, one per platform part.
- `clusters/home/secrets/`: SOPS-encrypted Secrets. Each app secret file includes its Namespace object.
- `PLAN.md`: build log, one numbered step per change.
