# T-21: Architecture page for chunk 2
chunk: 2 | test_cmd: `python3 -c "import html.parser as p; p.HTMLParser().feed(open('docs/architecture/index.html').read())"` | implementme: 1.23.0
issue: #52

> - [ ] T-21: Architecture page for chunk 2 (folders: docs/architecture/)

## Change
The page gets question cards. It describes the code as it is now.

## Approach
- rung: 5: edit the existing page in place. Keep text that is still true.
- shortcuts: none

## Done when
- Given the page, then section `8. Question cards` (id `cards`) has a navigation link and no script. Each card shows only its question until a click or tap flips it.
- Given each card question, then it asks "why", "when" or "what happens if" about a general idea, with no app, file or class name.
- Given each card answer, then it gives the idea in plain words, when to use it, what it costs, and one short example from this app that agrees with the code.
- Given the cards, then each main idea of the architecture has one card, and no idea has two.

## Files
- touch: `docs/architecture/index.html` (edit): the cards section.
- read: `<page instructions>`, `src/reports.py`.

## Tests
- test_cmd passes.

## Out of scope
- Any change to code or to the diagram.

## Questions
- none
