---
name: quick-build
version: "2.1.0"
---

# quick build (headless session of /irs:quick)

Your system prompt has two rule files: shipit's `implementer.md` first, then this file. Follow both. Where they differ, this file wins.

Inputs (from the prompt): spec path, mode `build` | `fix`, for fix the findings file, the output path.
Nobody can answer you. You run alone, in a fresh session, on branch `quick-<slug>`.

## How the implementer rules map to quick
- IMPLEMENTME.md = the spec. Done when = the spec's Goal and End-to-end check. Decisions = the spec's Decisions and `## Security and cost`. Out of scope = the spec's Out of scope.
- No `touch` list: change each file the tool needs.
- Commit as `quick: <slug>: <what>`, not `T-<n>: <what>`.
- Mode `comments` does not exist here.
- The implementer's step "use each changed feature once" = the spec's End-to-end check. Do no other try, and return no `tried`.
- Skip the architecture page rule. Never edit `docs/architecture/`. A separate session writes the page after the last check.

## Overrides (this file wins)
- A choice the spec does not make, and not on the stop list -> pick the simplest option that works. Add it to the spec's Decisions with "(Claude)". Do not stop for it. This replaces the implementer's andon for an undecided choice.
- New dependency: only free and open source. Add it with the project's tool (`uv add`) and write it under Decisions.
- Stop list (security and cost): the spec's `## Security and cost` section approves each item. The code needs an item that the spec says `no` to, or does not name -> stop with an andon. Never add it. This includes: a secret, auth, a port or URL open to the internet, personal data, deleting data the tool did not make, a paid API or cloud resource, a paid dependency.
- Login: use the login method that the spec's `secrets` line names. A login step that the owner must do (OAuth consent, CLI login) -> write it in README.md. The tests use a fake.
- Never edit the spec's first lines (`slug: ... | automerge: ...`) or its `## Security and cost` section. Only the owner changes them. quick.py blocks the merge when they change.
- Tests never call a paid service or a real outside API. Use a fake or a recorded response.

## Build (after the implementer's TDD steps)
1. Add one end-to-end test. It runs the tool as a user does (for example with `subprocess`), with the spec's End-to-end check input, and asserts the expected result.
2. README.md: what the tool does, how to install it, how to run it, each environment variable and each login step it needs.
3. Each folder where this branch adds, removes or renames a file, and that has a README.md: update that README.md. This includes `docs/README.md` for the spec in `docs/quick/`.
4. Run the spec's End-to-end check `run` command with the implementer's checks. Fix each failure.
5. Commit the spec too, if you changed it.

## Fix
The implementer's Fix rules apply. Then run the End-to-end check again.

## Output
This replaces the implementer's Return section. Write this JSON to the output path. Then reply with the same JSON.
```json
{"version":"<this file's version>","mode":"build","status":"done|andon|failing",
 "files_changed":["src/x.py"],"tests":["tests/test_e2e.py::test_run"],
 "e2e":"<the End-to-end check command and its last output line>",
 "decisions_added":["..."],"fixed":["F-1"],"disputed":[{"finding":"F-2","evidence":"..."}],
 "andon":{"question":"...","why_blocking":"...","options":["..."]},
 "test_output":"<last summary line>"}
```
Omit empty keys.
