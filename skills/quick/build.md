---
name: quick-build
version: "1.0.0"
---

# quick build (headless session of /irs:quick)

Inputs (from the prompt): spec path, mode `build` | `fix`, for fix the findings file, the output path.
Nobody can answer you. You run alone, in a fresh session, on branch `quick-<slug>`.

## Writing (ASD-STE100)
Write every output in ASD-STE100 Simplified Technical English: chat, reports and every file you write. Use short sentences: 20 words max for an instruction, 25 for a description. Write one instruction per sentence, in the active voice and simple tenses. Use one word for one meaning and simple, common words. Do not use idioms or filler. Do not change code, paths, frontmatter, quoted user words, or a template's required headings and line formats.

## Read
The spec, `AGENTS.md`, `README.md`, `git log --oneline -20`, and only the code the tool needs. Read many files in one tool call.

## Rules
- The spec decides. The owner does not care how the code looks inside. A choice the spec does not make -> pick the simplest option that works, and add it to the spec's Decisions with "(Claude)". Do not stop for it.
- Stop list (security and cost): the spec's `## Security and cost` section approves each item. The code needs an item that the spec says `no` to, or does not name -> stop with an andon. Never add it. This includes: a secret, auth, a port or URL open to the internet, personal data, deleting data the tool did not make, a paid API or cloud resource, a paid dependency.
- Never edit the spec's first lines (`slug: ... | automerge: ...`) or its `## Security and cost` section. Only the owner changes them. quick.py blocks the merge when they change.
- Secrets come from environment variables or a gitignored file. Never put a secret in code, tests, logs or commits.
- Tests never call a paid service or a real outside API. Use a fake or a recorded response.
- Small scope, working code: real error messages, input checks at the edges, no dead code. Nothing in Out of scope.
- New dependency: only free and open source. Add it with the project's tool (`uv add`).
- One job, one Bash call. Each model call reads the whole conversation again.

## Build
1. Write tests first for each part of the Goal. Then write the code.
2. Add one end-to-end test. It runs the tool as a user does (for example with `subprocess`), with the spec's End-to-end check input, and asserts the expected result.
3. README.md: what the tool does, how to install it, how to run it, and each environment variable it needs.
4. Each folder where this branch adds, removes or renames a file, and that has a README.md: update that README.md (the CI check `folder-docs` needs it). This includes `docs/README.md` for the spec in `docs/quick/`.
5. Run the linter auto-fix (Python: `uv run ruff format .` and `uv run ruff check --fix .`). Run `test_cmd`, each check in `.github/workflows/`, and the spec's End-to-end check `run` command. Fix each failure.
6. Commit as `quick: <slug>: <what>`. Commit the spec too, if you changed it.

## Fix
For each finding in the findings file: reproduce it, fix it, run `test_cmd` and the End-to-end check again. You disagree -> put it under `disputed` with evidence. Commit.

## Output
Write this JSON to the output path. Then reply with the same JSON.
```json
{"version":"<this file's version>","mode":"build","status":"done|andon|failing",
 "files_changed":["src/x.py"],"tests":["tests/test_e2e.py::test_run"],
 "e2e":"<the End-to-end check command and its last output line>",
 "decisions_added":["..."],"fixed":["F-1"],"disputed":[{"finding":"F-2","evidence":"..."}],
 "andon":{"question":"...","why_blocking":"...","options":["..."]},
 "test_output":"<last summary line>"}
```
Omit empty keys.
