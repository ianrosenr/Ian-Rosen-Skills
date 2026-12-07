# T-10: Architecture page, diagram and video for chunk 2
chunk: 2 | test_cmd: `python3 -c "import ast; ast.parse(open('docs/architecture/video/scenes.py').read())"` | implementme: 1.9.0
issue: #21

> - [ ] T-10: Architecture page, diagram and video for chunk 2 (folders: docs/architecture/)

## Change
Update the page and the narration for chunk 2. The database operator is now built, and the API talks to Postgres.

## Approach
- rung: 2: update the existing page and narration; keep chunk 1 text that is still true.
- analogy family: a press clipping office. Item store = the filing cabinet. Database operator = the office manager.
- shortcuts: TLS between the API and Postgres is not checked. Write "not checked"; do not claim encryption.

## Done when
- Given the page, when every acronym and infrastructure/security term is checked, then each is spelled out or explained at first use and has a glossary entry.
- Given the code at the end of this chunk, then the page, diagram and video describe it accurately; planned parts are marked "coming in chunk N".

## Files
- touch: `docs/architecture/index.html`, `docs/architecture/video/scenes.py`.
- read: `<page instructions>`, `docs/architecture/architecture.d2`.

## Tests
- test_cmd passes.

## Out of scope
- `architecture.d2`, `build.sh` and the MP4.

## Questions
- none
