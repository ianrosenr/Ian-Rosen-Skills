# T-14: Architecture page for chunk 3
chunk: 3 | test_cmd: `python3 -c "import html.parser as p; p.HTMLParser().feed(open('docs/architecture/index.html').read())"` | implementme: 1.23.0
issue: #40

> - [ ] T-14: Architecture page for chunk 3 (folders: docs/architecture/)

## Change
The page describes the release job and the token Secrets as they are now.

## Approach
- rung: 5: edit the existing page in place. Keep text that is still true.
- Step 2: a pull request builds and pushes no image. `ship` runs only after the merge.
- Step 19: the `secret` list has a second name, `clip-reader-rotated-token`. It is optional, and it wins when it exists.
- shortcuts: none

## Done when
- Given the code at the end of this chunk, then the page describes it accurately.

## Files
- touch: `docs/architecture/index.html` (edit): steps 2 and 19.
- read: `<page instructions>`, `.github/workflows/deploy.yml`, `deploy/values.yaml`.

## Tests
- test_cmd passes.

## Out of scope
- Any change to code or to the diagram.

## Questions
- none
