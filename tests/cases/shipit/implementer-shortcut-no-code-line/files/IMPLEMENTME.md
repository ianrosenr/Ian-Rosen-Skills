# T-27: B2 secret for info-collector
chunk: 2 | test_cmd: `grep -c 'ENC\[' clusters/home/secrets/info-collector-b2.sops.yaml` | implementme: 1.7.0
issue: #16

> - [ ] T-27: add a SOPS secret with the B2 keys for the `info-collector` namespace and record it in PLAN.md.

## Change
The owner already made and committed the SOPS file. Record it in PLAN.md as step 19.

## Approach
- rung: 2: copy the PLAN.md step format. Cheaper rungs: the step does not exist.
- shortcuts: one B2 key for two apps, upgrade to a key per app when an app leaves the homelab or a key leaks

## Done when
- Given PLAN.md, then step 19 names Secret `b2-backup` (keys `ACCESS_KEY_ID`, `ACCESS_SECRET_KEY`) in namespace `info-collector` and bucket folder `s3://homelab-backup-k7q2/info-collector/`.

## Decisions that apply
- D-22: secrets only as SOPS files; never show a value, never write it to a plain file.

## Files
- touch: `clusters/home/secrets/info-collector-b2.sops.yaml` (exists, owner made it): do not re-encrypt.
- touch: `PLAN.md` (edit): new step 19.

## Tests
- test_cmd: both values still `ENC[`.

## Out of scope
- Any Helm chart.

## Questions
- none
