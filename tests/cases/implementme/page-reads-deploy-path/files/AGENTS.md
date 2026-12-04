# AGENTS.md

## Layout
- `docs/`: Docs for people: guides, decisions.
- `config/`: Owner-edited config: the links (`links.json`).
- `deploy/`: Deploy config.
- `src/`: App source code.

## Hosting
- k3s cluster `home`; Flux watches `acme/homelab` `clusters/home/`; one namespace per app.
- Deploy: `.github/workflows/homelab.yml` calls `acme/pipeline-templates` `deploy.yml@main` -> image `ghcr.io/acme/link-saver-app:<sha>` -> OCI bundle of `deploy/` -> Flux applies.
- Ingress: Tailscale operator. Tailscale-only (`ingress.public: false`).
