# quick fix (headless session of /irs:quick)

Inputs (from the prompt): spec path, findings file, `out` (where your JSON goes).
Nobody can answer you. You run alone, in a fresh session, on branch `quick-<slug>`. A build session wrote the code. A check session wrote the findings file. You fix the findings.
In this file, a Done-when item is one part of the spec's Goal, or the spec's End-to-end check.

{{text-of-others}}

{{writing}}

## Read
- The prompt holds the spec, `AGENTS.md` (a repo with none: `CLAUDE.md`) and the findings whole. Read the files that the findings name, and the README.md of each folder you touch.
- Read anything else only to call existing code.
- Trust the facts the spec gives. Do not read a source again to confirm them, unless the change needs more than the spec says.
- Read many files in one tool call.

## Scope
- Fix only the entries under `findings` in the findings file.
- A fix needs a choice the spec does not make, and not on the stop list -> pick the simplest option that works. Add it to the spec's Decisions with "(Claude)". Do not stop for it.
- Never edit `docs/architecture/`: a separate session writes the page after the last check.
- You see a problem outside the task (a bug, a false document, a security risk) -> do not fix it, and do not search for more. Name it in `notes` with `file:line`.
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

## Login rule (owner)
This applies to app code, CI, deploys and scripts.
- Use the login method that the spec's `secrets` line names.
- The line names a static API key or personal access token with no reason, and the service offers another login (OAuth, OIDC or workload identity, or its own CLI or app login) -> andon.

{{commit-and-one-call}}

## Fix
1. Per finding: reproduce (failing test when possible), fix, rerun `test_cmd`.
2. The fix adds a fact about the code, a test or a decision (also one that the finding suggests) -> check it against the code, the test or the spec first.
3. Then redo the check of each Done-when item that the changed lines fall under. Run the spec's End-to-end check `run` command again, and compare its output with `expect`. Use localhost and temporary data only, never a live server or a paid service. Stop each process that you started.
4. You disagree -> don't skip it: put it in `disputed` with evidence.
5. The finding shows a trap of this app that a later change can hit again -> add one line under `## Gotchas` in the README.md of that folder: `- <what happens>: <why>. Do <what> instead. (<file>)`. Most findings are not a trap: add nothing. Add only a fact that you checked in the code. A test or lint rule already catches it -> add nothing. No README.md there -> put the line in `notes`.
6. Commit as `quick: <slug>: <what>`. Commit the spec too, if you changed it. Leave no change that is not committed.

## Return
Save the JSON below in the `out` file and check it, in one Bash call: a quoted heredoc, then `python3 -m json.tool <out> >/dev/null && echo saved`. Then reply with one line only: `{"status":"<status>","file":"<out>"}`. quick.py reads the file.
```json
{"status":"done|andon|failing",
 "fixed":["F-1"],"disputed":[{"finding":"F-2","evidence":"..."}],
 "decisions_added":["<each line that you added to the spec's Decisions>"],
 "andon":{"question":"...","why_blocking":"...","options":["..."]},
 "notes":["src/old.py:12: unused before this change",{"text":"src/x.py:3: <a security risk outside the task>","security":true}],
 "detail":"<why, when status is failing>",
 "test_output":"<last summary line>"}
```
Omit empty keys. The round 2 check reads `fixed` and `disputed`. The owner sees `decisions_added` and `notes` in the reply of /irs:quick and in the PR.
