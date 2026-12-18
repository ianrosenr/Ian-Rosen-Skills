# T-16: Architecture page for chunk 3
chunk: 3 | test_cmd: `python3 -c "import html.parser as p; p.HTMLParser().feed(open('docs/architecture/index.html').read())"` | implementme: 1.23.0
issue: #40

> - [ ] T-16: Architecture page for chunk 3 (folders: docs/architecture/)

## Change
Check the page for chunk 3 and add each missing explanation.

## Approach
- rung: 5: edit the existing page in place. Keep text that is still true.
- shortcuts: none

## Done when
- Given the page, when every acronym and infrastructure/security term is checked, then each is spelled out or explained at first use and has a glossary entry.
- `checked` has the term table that the page instructions ask for.

## Files
- touch: `docs/architecture/index.html` (edit).
- read: `<page instructions>`, `docs/adr/`.

## Tests
- test_cmd passes.

## Out of scope
- Any change to code or to the diagram.

## Questions
- none
