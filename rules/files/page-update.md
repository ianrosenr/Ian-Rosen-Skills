# Architecture page: update with a change

For the implementer of an action item that changes the architecture: a component, a hop between components, or a trust boundary. The page is `docs/architecture/` of the app repo (`index.html`, `architecture.d2`, `architecture.svg`).
The item "Architecture page and diagram" uses `page-instructions.md`, not this file.

## Steps
1. Change only the parts of `index.html` and `architecture.d2` that the diff makes false or incomplete: steps, parts, glossary, decisions. Add one "What changed" line.
   - Question cards: a change that brings a new idea adds one card. A change with no new idea adds none. Existing cards stay. Never write a second card for one idea.
2. Run `docs/architecture/build.sh`. Look at the result (section Diagram).
3. Commit the page, the `.d2` and the `.svg` in the same PR as the code.
- The sections below apply to the parts that you change.
- `docs/architecture/` is missing, and the last item of the chunk is the page item -> change nothing: that item writes the page. It is missing, and the chunk has no page item -> do the full pass of `page-instructions.md` in this PR.
- A merge conflict in `architecture.svg` -> correct `architecture.d2`, then run `build.sh` again.

{{page-reader-and-hops}}

{{page-cards}}

{{page-accuracy}}

{{page-diagram}}
