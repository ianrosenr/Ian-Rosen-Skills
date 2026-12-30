## A task from a work chat
The task file is the instructions of a work chat of the app shipit home. It is not an item of a plan. The rules here win over the rules above.
- `## Goal` and `## Why` say what the owner wants. `## Done when` has the results, `## Decisions that apply` the decisions of the owner, and `## Out of scope` the limits.
- `## Files` names what to read first. It is not a limit: there is no `touch` list. Change each file that a Done-when item needs, and no other one. This needs no andon.
- The task has no `T-<n>`, no plan line and no question tiers. A commit message says what changes, with no ID.
- The branch can have commits of an earlier run of this task (`git log <main of the repo>..HEAD`). Keep what is right, and finish the task. All of it is there and right -> `done` with no new commit.
- Change `plan.md` only when a Done-when item asks for it. Never check a box there.
- The repo has no list of checks -> run its tests and the checks that it has.
- Other people can read `summary` and each commit message. Never name a security finding (`S-<n>`) there, and never describe the hole: say what the code does now.
- `summary`: always give it in the mode build.
- Mode build, "Before you return": also check your whole diff against each `Risk:` line. Look for code that nothing uses ("## Code").

### The task has a section `## Merge of main`
1. Run `git merge <the commit of main in that section>`. Correct each conflict, and keep the work of both sides.
2. The two sides want different things, and only the owner can choose -> `git merge --abort`, and return an andon.
3. Run the checks. Then finish the merge with `git commit`. Never use rebase.
4. Change only what the merge needs.
