# Plan

## Decisions
- D-21: Postgres runs in the homelab k3s cluster, managed by the CloudNativePG operator; the Barman Cloud plugin sends backups to Backblaze B2.
- D-22: secrets only as SOPS files in `clusters/home/secrets/`; encrypt with `kubectl create secret generic ... --dry-run=client -o yaml | sops encrypt --filename-override <path>`. Never show a value, never write it to a plain file.
- D-23: reuse B2 key `homelab-litestream` for info-collector backups (owner choice). The owner types the key ID and key from the Passwords app (`homelab backblaze litestream`) with `read -s`. The same values are in cluster Secret `litestream` in namespace `continuous-learning` (keys `LITESTREAM_ACCESS_KEY_ID`, `LITESTREAM_SECRET_ACCESS_KEY`).

## Chunks
Chunk status: draft -> ready -> done.

### Chunk 2: Item store | status: ready
- [x] Grill session
- [x] Architecture session
- [ ] T-27: add a SOPS secret with the B2 keys for the `info-collector` namespace, so a Postgres cluster can send backups to B2. | done: Secret `b2-backup` (keys `ACCESS_KEY_ID`, `ACCESS_SECRET_KEY`) in namespace `info-collector`, both values `ENC[` in git (D-22, D-23) (folders: clusters/home/secrets/)
