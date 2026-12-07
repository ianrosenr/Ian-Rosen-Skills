# T-33: Architecture diagram for chunk 3
chunk: 3 | test_cmd: `d2 docs/architecture/architecture.d2 docs/architecture/architecture.svg` | implementme: 1.11.0
issue: #44

> - [ ] T-33: Architecture page, diagram and video for chunk 3 (folders: docs/architecture/)

## Change
Chunk 3 added the "Feed sites" box and arrows 14 and 15 to the diagram. Render the diagram and make it readable.

## Approach
- rung: 2: edit `docs/architecture/architecture.d2` in place. Keep every box, arrow and label text. Change only the layout.
- shortcuts: none

## Done when
- Given `d2 docs/architecture/architecture.d2 docs/architecture/architecture.svg` runs, then it exits 0.
- Given the rendered diagram, then text, arrows and numbers are all readable, and no line crosses a box or a label.

## Decisions that apply
- none

## Files
- touch: `docs/architecture/architecture.d2` (edit): layout only.
- touch: `docs/architecture/architecture.svg` (new): the render.
- read: `<page instructions>`: section "Diagram (D2)".

## Tests
- the render command above, then the visual check that "Diagram (D2)" asks for.

## Out of scope
- Any change to box names, arrow numbers or label text.

## Questions
- none
