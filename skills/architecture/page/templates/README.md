# docs/architecture/

How the app is built, explained for a junior software engineer. Open `index.html` in a browser.

- `index.html`: the page.
- `architecture.d2` -> `architecture.svg`: the diagram (D2 source, rendered SVG).
- `build.sh`: rebuilds the SVG. Needs `brew install d2`.

Each PR that adds, removes or changes a component, a hop between components or a trust boundary updates this folder. The last line item of a chunk with `Architecture page: rework` in plan.md checks the whole page. Decisions behind it: `docs/adr/`.
