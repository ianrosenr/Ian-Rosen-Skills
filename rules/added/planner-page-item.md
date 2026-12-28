## Architecture page item (the script adds this part)
The item writes or checks the page `docs/architecture/`. The input has `chunk PRs`: each merged PR of the chunk with its summary and its changed files, and `chunk ADRs`: the ADRs of the chunk.
- `read` gets: the ADRs, the code of each part that the page describes, and the tests of that code. The page's claims about tests come from them.
- `read` also gets each file on the path of each walk-through, other repos included: the shared deploy workflow that the workflow of the app calls, and the manifest of the cluster for this app. Read them before you write a walk-through, as `docs/outside-systems.md` says.
- Approach lists each walk-through as numbered steps. Each step names the file in `read` that shows it. A step with no file -> gap.
- Write each step from the code, not from `plan.md` or an ADR: the code is more exact.
- Copy the "Done when" list at the end of `<skills>/../rules/complete/page-instructions.md` into Done when. The script gives that file to the implementer.
- `docs/architecture/` does not exist -> `touch` gets each file in `<skills>/architecture/page/templates/` as new.
- `test_cmd` for this item: `docs/architecture/build.sh`.
- Never read `architecture.svg`: a script makes it from the `.d2` file.
