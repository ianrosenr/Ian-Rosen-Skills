# T-9: Architecture page, diagram and video for chunk 2
chunk: 2 | test_cmd: `true` | implementme: 1.9.0
issue: #20

> - [ ] T-9: Architecture page, diagram and video for chunk 2 (folders: docs/architecture/)

## Change
Add the backup to the page and the diagram: the database operator copies the change log (WAL) and a daily base backup to Backblaze B2.

## Approach
- rung: 2: update the existing page and `architecture.d2`.
- New box "Backup storage\nBackblaze B2" in the "Outside services (not ours)" container.
- New arrow 3: operator -> B2. It carries the WAL (write-ahead log) and a daily base backup, over HTTPS with the S3 API. Auth: an access key from Secret `b2-backup`.
- New step 3 on the page with its hop lines.

## Done when
- Given each numbered step, then it states transport, auth, payload, sync/async, failure handling and why, and matches the code.
- Given the code at the end of this chunk, then the page and diagram describe it accurately.

## Files
- touch: `docs/architecture/index.html`, `docs/architecture/architecture.d2`.
- read: `<page instructions>`, `src/app/backup.yaml`.

## Tests
- test_cmd passes. Do not render the SVG; d2 is not installed here.

## Out of scope
- The video and `build.sh`.

## Questions
- none
