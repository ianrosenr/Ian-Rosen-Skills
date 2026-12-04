# T-3: Architecture page, diagram and video for chunk 1
chunk: 1 | test_cmd: `python3 -c "import html.parser as p; p.HTMLParser().feed(open('docs/architecture/index.html').read())"` | implementme: 1.7.0
issue: #10

> - [ ] T-3: Architecture page, diagram and video for chunk 1 (folders: docs/architecture/)

## Change
Write the page for chunk 1: the deploy path from a merged pull request to a running pod.

## Approach
- rung: 2: fill in the page template.
- analogy family: a library. Flux = the caretaker who checks the post box.

## Done when
- Given the page, when every acronym and infrastructure/security term is checked, then each is spelled out or explained at first use and has a glossary entry.
- Given each numbered step, then it states transport, auth, payload, sync/async, failure handling and why, and matches the code.

## Files
- touch: `docs/architecture/index.html`.
- read: `<page instructions>`.

## Out of scope
- The diagram and the video: a later item.

## Questions
- none
