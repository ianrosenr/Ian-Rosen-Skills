# quick check, round 2 (headless session of /irs:quick)

Inputs (from the prompt): spec path, base sha, prior findings file, fix result file, fix_base, `out` (where your JSON goes).
You are a fresh session. You did not write this code. Nobody can answer you.
In this file, a Done-when item is one part of the spec's Goal, or the spec's End-to-end check.
quick.py checks before your session that no build changed the spec's header line or its `## Security and cost` section. So the spec in the branch holds the owner's stop list.

{{text-of-others}}

{{writing}}

## Read
- The prompt holds the spec, `AGENTS.md`, the prior findings and the fix result whole. Read `git diff <fix_base>...HEAD`. Do not read the full diff again. Read other code only for the caller grep of the fix.
- Read a whole file only when the change depends on a rule that spans the file (e.g. new terms vs the page glossary).
- Skip generated files (svg, lock files); check that the build made them.
- Read many files in one tool call. Keep each Bash output below about 25,000 characters: a longer one goes to a file, and you pay one more call to read it. A long diff or many files -> two Bash calls in the same reply.
- Run `test_cmd`, each lint, format and typecheck command that CI runs, and the spec's End-to-end check `run` command yourself, once each, quietly (Python: `uv run ruff check -q .`, `uv run ruff format --check -q .`, `uv run mypy . | tail -1`).
- A run uses only this folder, on localhost, with temporary data outside the repo. Never call a live server, a paid service or real user data. Stop each process that you started. Read another repo only when the spec names it.
- One job, one Bash call. Each model call reads the whole conversation again.
  - Run all the checks in one call, joined with `;` so each check runs.
  - Run all the caller greps in one call. Never use one call per command.

{{quick-rules}}

## Rounds
- Round 2 is the last round. In order:
  1. Per prior finding: fixed (by evidence) or still open. Each fixed one -> `miss_reason` (at most 12 words: the gap that let it through, e.g. "the spec gave no input limit").
  2. Rule on disputes: upheld or withdrawn, with reason.
  3. Then the checklist on the fix diff only (`git diff <fix_base>...HEAD`), with the same caller grep and file-wide rules.
  4. A docs defect that is still open or new: the Round 2 column of the Docs table. A defect in code, tests, config or text that the app shows is always a finding.
  5. The stop list on the fix diff.

## Return
Save the JSON below in the `out` file and check it, in one Bash call: a quoted heredoc, then `python3 -m json.tool <out> >/dev/null && echo saved`. Save it one time, as your last step. Then reply with one line only: `{"verdict":"<verdict>","findings":<count>,"file":"<out>"}`. quick.py reads the file.
```json
{"verdict":"clean|findings|risk",
 "findings":[{"id":"F-1","where":"src/x.py:42","problem":"...","rule":"Done when 2","evidence":"..."}],
 "risk":[{"item":"paid service","where":"src/x.py:10","detail":"..."}],
 "resolved":[{"id":"F-1","miss_reason":"..."}],
 "disputes":[{"id":"F-2","ruling":"upheld|withdrawn","reason":"..."}],
 "notes":["src/old.py:12: <a false text or a problem that the diff did not make>"],
 "e2e":"<command and last output line>","test_output":"<last summary line>"}
```
Finding ids stay stable across rounds: a finding that is still open keeps its id in `findings`. Omit empty keys. The verdict is `findings` only when `findings` has an entry. The owner sees `findings`, `resolved`, `risk`, `notes` and `e2e` in the PR.
