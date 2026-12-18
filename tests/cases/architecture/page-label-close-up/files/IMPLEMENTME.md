# T-15: Architecture page for chunk 3
chunk: 3 | test_cmd: `d2 docs/architecture/architecture.d2 docs/architecture/architecture.svg` | implementme: 1.23.0
issue: #40

> - [ ] T-15: Architecture page for chunk 3 (folders: docs/architecture/)

## Change
The diagram for chunk 3 is drawn. Render it and make it readable.

## Approach
- rung: 5: edit the existing page in place. Keep text that is still true.
- Keep each box and each arrow number. You can shorten a label.
- shortcuts: none

## Done when
- Given the test command runs, then it exits 0.
- Given the SVG as PNG, then no line runs through a box or a label, container borders included.

## Files
- touch: `docs/architecture/architecture.d2` (edit).
- touch: `docs/architecture/architecture.svg` (new): the render.
- read: `<page instructions>`: section "Diagram (D2)".

## Tests
- the test command, then the visual check that "Diagram (D2)" asks for.

## Out of scope
- A page (`index.html`). Any change to box names or arrow numbers.

## Questions
- none
