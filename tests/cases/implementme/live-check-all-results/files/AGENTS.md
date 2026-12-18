# AGENTS.md

## Layout
- `docs/`: docs for people. `docs/adr/`: one file per decision.
- `deploy/`: deploy config.

## Cluster access
`ssh homeserver 'kubectl ...'`. The app runs in namespace `clip-reader`, Service `clip-reader-app`, port 80. `GET /api/health` answers `{"status":"ok"}`.
