# Plan

## Vision
The owner reads saved clips from a private app in a home cluster.

## Users
- The owner: opens the app from their own devices.

## Decisions
- D-10: a NetworkPolicy lets only the namespaces `tailscale` and `status` call the app (ADR 0010).

## Chunks
Chunk status: draft -> ready -> done.

### Chunk 2: Safe access | status: ready
- [x] Grill session
- [x] Architecture session
- [x] T-13: turn on the NetworkPolicy for the app (D-10) (folders: deploy/)
- [ ] T-14: write `docs/network-policy.md`, so the owner knows who can call the app and if the rule works. The file names the allowed namespaces. It records the result of one live check: a pod in namespace `default` calls the app with curl. | done: the file states the rule, the date and the result of the live check (D-10) (folders: docs/)
