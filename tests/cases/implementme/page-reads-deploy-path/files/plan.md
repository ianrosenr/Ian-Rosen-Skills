# link-saver

## Vision
Save links from any device and list them later.

## Decisions
### In force
| id | decision |
|---|---|
| D-1 | Python 3.12, FastAPI, uv (ADR 0001). |

## Chunks

### Chunk 1: List links | status: ready
Links live in `config/links.json`; `GET /api/v1/links` lists them. The page explains two walk-throughs: the owner adds a link and it goes live; a caller lists links.

- [x] Grill session
- [x] Architecture session
- [x] T-1: Links config: `config/links.json` holds the links. | done: tests pass (folders: src/)
- [x] T-2: List links: `GET /api/v1/links` returns the links. | done: tests pass (D-1) (folders: src/)
- [ ] T-3: Architecture page, diagram and video for chunk 1 (folders: docs/architecture/)
