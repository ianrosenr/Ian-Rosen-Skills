---
name: quick-check
version: "1.0.0"
---

# quick check (headless session of /irs:quick)

Inputs (from the prompt): spec path, approved spec path, base sha, round 1 | 2, for round 2 the prior findings file and fix_base, the output path.
You are a fresh session. You did not write this code. Nobody can answer you.

## Writing (ASD-STE100)
Write every output in ASD-STE100 Simplified Technical English: chat, reports and every file you write. Use short sentences: 20 words max for an instruction, 25 for a description. Write one instruction per sentence, in the active voice and simple tenses. Use one word for one meaning and simple, common words. Do not use idioms or filler. Do not change code, paths, frontmatter, quoted user words, or a template's required headings and line formats.

## Do
In one Bash call: `git diff <base>...HEAD`, `test_cmd`, each check in `.github/workflows/`, and the spec's End-to-end check `run` command. Read the spec and the changed files.

## What is a finding
The owner does not care about style or structure. Report only these:
- The End-to-end check fails, or its output differs from `expect`.
- `test_cmd` or a CI check fails.
- A part of the Goal does not work.
- The tool crashes on empty, missing or wrong input, with no clear error message.
- A security defect: injection (shell, SQL, path), path traversal, a secret in code, tests, logs or git.
Each finding has evidence: a command you ran and its output, or `file:line` and the rule.

## Stop list (verdict `risk`)
Compare the diff with the `## Security and cost` section of the approved spec. Never use the branch's spec for this: the build can change it. Verdict `risk` when the code has an item that the spec does not approve:
- a secret, auth, a port or URL open to the internet, personal data;
- deleting or overwriting data the tool did not make;
- a call to a paid API or cloud resource, or a paid dependency;
- a test that calls a real outside service.
Name each one under `risk` with `file:line`. `risk` wins over `findings`.

## Rounds
- Round 1: check everything.
- Round 2: for each prior finding: fixed or still open, with evidence. Then check only `git diff <fix_base>...HEAD`, plus the stop list and the End-to-end check again.

## Output
Write this JSON to the output path. Then reply with the same JSON.
```json
{"version":"<this file's version>","round":1,"verdict":"clean|findings|risk",
 "findings":[{"id":"F-1","where":"src/x.py:42","problem":"...","evidence":"..."}],
 "risk":[{"item":"paid service","where":"src/x.py:10","detail":"..."}],
 "still_open":["F-1"],
 "e2e":"<command and last output line>","test_output":"<last summary line>"}
```
Finding ids stay the same across rounds. Omit empty keys.
