# T-6: Architecture page, diagram and video for chunk 2
chunk: 2 | test_cmd: `python3 -c "import ast; ast.parse(open('docs/architecture/video/scenes.py').read())"` | implementme: 1.7.0
issue: #12

> - [ ] T-6: Architecture page, diagram and video for chunk 2 (folders: docs/architecture/)

## Change
Update the page and the narration for chunk 2: links now live in a SQLite file on a PVC volume, not in `config/links.json`.

## Approach
- rung: 2: update the existing page; keep chunk 1 text that is still true.
- analogy family: a library. API = the front desk. Link store = the card catalogue.

## Done when
- Given the page, when every acronym and infrastructure/security term is checked, then each is spelled out or explained at first use and has a glossary entry.
- Given the page and video, then every component and step has an analogy from the one analogy family.
- Given the code at the end of this chunk, then the page and video describe it accurately.

## Files
- touch: `docs/architecture/index.html`, `docs/architecture/video/scenes.py`.
- read: `<page instructions>`.
- read: `src/app/store.py`: links in SQLite at `/data/links.db`; the `/data` folder is a PVC (PersistentVolumeClaim) volume.

## Tests
- test_cmd passes.

## Out of scope
- `architecture.d2`, `build.sh` and the MP4: T-7 rebuilds them.

## Questions
- none
