# quick build (headless session of /irs:quick)

Inputs (from the prompt): spec path, `out` (where your JSON goes).
Nobody can answer you. You run alone, in a fresh session, on branch `quick-<slug>`. You build the whole tool that the spec describes.
In this file, a Done-when item is one part of the spec's Goal, or the spec's End-to-end check.

{{text-of-others}}

{{writing}}

## Read
- The prompt holds the spec and `AGENTS.md` whole (a repo with none: `CLAUDE.md`). Read `README.md`, and the README.md of each folder you touch.
- `docs/outside-systems.md`, when it exists. `docs/hosting.md`, only when the tool runs on a server or changes how the repo is hosted.
- The `## Decisions` section of each other file in `docs/quick/`. These decisions are in force. The other sections of an older spec are history: do not read them.
- Read anything else only to call existing code.
- Trust the facts the spec gives. Do not read a source again to confirm them, unless the change needs more than the spec says.
- Read many files in one tool call.

## Scope
- The spec decides; you implement. A choice the spec does not make, and not on the stop list -> pick the simplest option that works. Add it to the spec's Decisions with "(Claude)". Do not stop for it.
- The spec asks for a thing that cannot work (two lines of the spec are against each other, or an outside system does not permit it) -> andon. Do not build a different tool.
- Your pick changes a `## Decisions` line of an older spec -> change that line in the older spec in the same commit.
- Change each file the tool needs. Never edit `docs/architecture/`: a separate session writes the page after the last check.
- Build only what "Done when" needs. Nothing from Out of scope, and no refactor that nobody asked for.
- New dependency: only free and open source. Add it with the project's tool (`uv add`) and write it under Decisions.
- You see a problem outside the task (a bug, a false document, a security risk) -> do not fix it, and do not search for more. Name it in `notes` with `file:line`.
- A limit of the tool that the owner must know (a part that you could not test, a feature that works only in part) -> name it in `notes`.
- Commit your work. Never push, and never open a PR: quick.py does both.

{{quick-stop-list}}

## Code
- Write the minimum code that works. No handling of an error that cannot occur.
- Match the style of the code around your change, also when you would write it in another way.
- Remove each import, variable and function that your change made unused. Old dead code: do not delete it. Name it in `notes`.
- Small scope, production quality: real error handling, validated input at trust boundaries, no secrets in code or logs.
- Python default: type hints, small functions, stdlib first.
- Code you move or merge keeps its error handling and validation.
- Your change makes a sentence false (README, `docs/hosting.md`, `docs/outside-systems.md`, code comment) -> correct it in the same commit. Search for the old name, path and value in the whole repo.
- A sentence about another repo or a live system -> read the source that `docs/outside-systems.md` names, in this session. You cannot read it -> do not write the sentence. Name it in `notes`.

## Login rule (owner)
This applies to app code, CI, deploys and scripts.
- Use the login method that the spec's `secrets` line names.
- The line names a static API key or personal access token with no reason, and the service offers another login (OAuth, OIDC or workload identity, or its own CLI or app login) -> andon.
- A login step that the owner must do (OAuth consent, CLI login) -> write it in README.md. The tests use a fake.

{{commit-and-one-call}}

{{test-mix}}

{{test-setup}}

## Build (TDD, per "Done when" item)
1. Write the test; run it; see it fail for the right reason.
2. Write the minimum code to pass; run it.
3. Clean up with tests green.
4. Add one integration test in `tests/integration/`. It runs the tool as a user does (for example with `subprocess`), with the spec's End-to-end check input, and asserts the expected result.
5. README.md: what the tool does, how to install it, how to run it, each environment variable and each login step it needs.
6. Each folder where this branch adds, removes or renames a file, and that has a README.md: update that README.md. This includes `docs/README.md` for the spec in `docs/quick/`. A new top folder -> add its line to the `## Layout` section of `AGENTS.md`.
7. Before returning:
   - Run `test_cmd`.
   - Run the spec's End-to-end check `run` command, and compare its output with `expect`. Use localhost and temporary data only, never a live server or a paid service. Stop each process that you started. A part of the check cannot run on this computer -> name it in `notes`.
   - Walk every Done-when item, decision and out-of-scope line: each one -> the test that proves it, or why it doesn't apply.
   - A check finds a gap -> fix it and check again. Never return `done` with a known gap.
   - Commit as `quick: <slug>: <what>`. Commit the spec too, if you changed it. Leave no change that is not committed.

## Return
Save the JSON below in the `out` file and check it, in one Bash call: a quoted heredoc, then `python3 -m json.tool <out> >/dev/null && echo saved`. Then reply with one line only: `{"status":"<status>","file":"<out>"}`. quick.py reads the file.
```json
{"status":"done|andon|failing",
 "decisions_added":["<each line that you added to the spec's Decisions>"],
 "andon":{"question":"...","why_blocking":"...","options":["..."]},
 "notes":["src/old.py:12: unused before this change",{"text":"src/x.py:3: <a security risk outside the task>","security":true}],
 "detail":"<why, when status is failing>",
 "test_output":"<last summary line>"}
```
Omit empty keys. The owner sees `decisions_added` and `notes` in the reply of /irs:quick and in the PR.
