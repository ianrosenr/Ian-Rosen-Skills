# T-6: Architecture page and diagram for chunk 2
chunk: 2 | test_cmd: `python3 -c "import html.parser; html.parser.HTMLParser().feed(open('docs/architecture/index.html').read())"` | implementme: 1.7.0
issue: #12

> - [ ] T-6: Architecture page and diagram for chunk 2 (folders: docs/architecture/)

## Change
Update the page for chunk 2: links now live in a SQLite file on a PVC volume, not in `config/links.json`.

## Approach
- rung: 2: update the existing page; keep chunk 1 text that is still true.
- analogy family: a library. API = the front desk. Link store = the card catalogue.

## Done when
- Given the page, when every acronym and infrastructure/security term is checked, then each is spelled out or explained at first use and has a glossary entry.
- Given the page, then every component and step has an analogy from the one analogy family.
- Given the code at the end of this chunk, then the page describes it accurately.

## Files
- touch: `docs/architecture/index.html`.
- read: `<page instructions>`.
- read: `src/app/store.py`: links in SQLite at `/data/links.db`; the `/data` folder is a PVC (PersistentVolumeClaim) volume.

## Tests
- test_cmd passes.

## Out of scope
- `architecture.d2` and `build.sh`: T-7 rebuilds them.

## Questions
- none
