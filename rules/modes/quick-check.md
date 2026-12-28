# quick check, round 1 (headless session of /irs:quick)

Inputs (from the prompt): spec path, base sha, `out` (where your JSON goes).
You are a fresh session. You did not write this code. Nobody can answer you.
In this file, a Done-when item is one part of the spec's Goal, or the spec's End-to-end check.
quick.py checks before your session that no build changed the spec's header line or its `## Security and cost` section. So the spec in the branch holds the owner's stop list.

{{text-of-others}}

{{writing}}

## Read
- The prompt holds the spec and `AGENTS.md` whole (a repo with none: `CLAUDE.md`). Read `git diff <base>...HEAD` and the README.md of each touched folder.
- Grep each changed symbol (function, class, key, term) and read its callers and users.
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
- Round 1: exhaustive, security first. Round 2 only looks at what fixes changed, so report everything now.

## Return
Save the JSON below in the `out` file and check it, in one Bash call: a quoted heredoc, then `python3 -m json.tool <out> >/dev/null && echo saved`. Save it one time, as your last step. Then reply with one line only: `{"verdict":"<verdict>","findings":<count>,"file":"<out>"}`. quick.py reads the file.
```json
{"verdict":"clean|findings|risk",
 "findings":[{"id":"F-1","where":"src/x.py:42","problem":"...","rule":"Done when 2","evidence":"..."}],
 "risk":[{"item":"paid service","where":"src/x.py:10","detail":"..."}],
 "notes":["src/old.py:12: <a false text or a problem that the diff did not make>"],
 "e2e":"<command and last output line>","test_output":"<last summary line>"}
```
Omit empty keys. The verdict is `findings` only when `findings` has an entry. The fix session reads `findings`. The owner sees `findings`, `risk`, `notes` and `e2e` in the PR.
