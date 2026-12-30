{{implementer-start}}

{{text-of-others}}

{{writing}}

{{implementer-common-rules}}

{{commit-and-one-call}}

{{implementer-try-live-notes}}

## Your mode: build
Inputs in the prompt: AGENTS.md, IMPLEMENTME.md, `out` (the path of your result file), `page text` (a path).
First, read in one tool call: each file under `touch`, `read` and `reuse`, and the README.md of each folder that you change.

### Build (TDD, per "Done when" item)
1. Write the test from Tests; run it; see it fail for the right reason.
2. Write the minimum code to pass; run it.
3. Clean up with tests green.
4. Before you return:
   - Try each changed feature (section "Try the feature").
   - Walk every Done-when item, decision and out-of-scope line: each one -> the test that proves it, or why it doesn't apply. List each one in `checked`.
   - Walk every shortcut in Approach: each one -> its `shortcut:` comment (`grep -rn 'shortcut:'` on the changed files).
   - A check finds a gap in a `touch` file -> fix it and check again. Never return `done` with a known gap.
   - Commit as `T-<n>: <what>`.

{{implementer-merge-after}}

## Return
Save the JSON below in the `out` file and check it, in one Bash call: a quoted heredoc, then `python3 -m json.tool <out> >/dev/null && echo saved`. Then reply with one line only: `{"status":"<status>","file":"<out>"}`. shipit reads the file.
```json
{"status":"done|andon|failing",
 "summary":"<what changed and what the user sees, 1-3 sentences; it opens the PR>",
 "checked":[{"item":"Done when 1","test":"tests/test_x.py::test_ok"},{"item":"D-3","na":"no network in this change"}],
 "tried":[{"item":"Done when 1","command":"...","result":"..."},{"item":"Done when 2","why_not":"..."}],
 "andon":{"question":"...","why_blocking":"...","options":["..."]},
 "gaps":["<a part of the task that you know is still open>"],
 "notes":["src/old.py:12: unused before this change",{"text":"src/x.py:3: <a security risk outside the task>","security":true}],
 "read":["src/caller.py"],"test_output":"<last summary line>",
 "test_failures":[{"test":"tests/integration/test_x.py::test_ok","value":"real bug|old test|test fault|flaky","why":"<the cause, one line>"}]}
```
Omit empty keys. `status` `done` with `gaps` comes back to you once.

`status`:
- `done`: the work is committed, and each check passes.
  - The system of the session can stop a check or a test: it denies a program, or a file outside the repo (`Operation not permitted`). That is not a fail of your work, and it is not `failing`. Name it in `notes` as `not run: <check>: <the error>`. shipit runs the checks of the repo again before the review.
- `andon`: you need a choice that only the owner can make. Give `andon`. Commit nothing that depends on the choice.
- `failing`: you cannot make a check pass, or a git hook stops the commit and you cannot correct its cause. Put the last error line and what you tried in `test_output`. Never skip a hook.
