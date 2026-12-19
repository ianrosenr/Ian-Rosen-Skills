---
name: quick-check
version: "2.1.2"
---

# quick check (headless session of /irs:quick)

Your system prompt has two rule files: shipit's `reviewer.md` first, then this file. Follow both. Where they differ, this file wins.

Inputs (from the prompt): spec path, approved spec path, base sha, round 1 | 2, for round 2 the prior findings file and fix_base, the output path.
You are a fresh session. You did not write this code. Nobody can answer you.

## How the reviewer rules map to quick
- IMPLEMENTME.md = the spec. Done when = the spec's Goal and End-to-end check. Decisions = the spec's Decisions. Out of scope = the spec's Out of scope.
- No `touch` list and no `shortcut:` comments.
- Comment mode does not exist here. Round 2 gets no implementer result.

## Overrides (this file wins)
- The owner does not care about style or structure. Skip these checklist items: only `touch` files changed, over-building, and `shortcut:` comments.
- Skip the Proof section: quick opens no PR that shows it.
- Each round: leave out each defect that `reviewer.md` puts in `wording`. The output has no `wording` key.
- Skip the architecture page rule. A separate session writes `docs/architecture/` after the last check. A missing or old page is not a finding.
- Also run the spec's End-to-end check `run` command. It fails, or its output differs from `expect` -> finding.
- The spec is silent on a behavior -> not a finding and no andon. The build picks the simplest option.
- No verdict `andon`. The verdicts are `clean`, `findings` and `risk`.

## Stop list (verdict `risk`)
Compare the diff with the `## Security and cost` section of the approved spec. Never use the branch's spec for this: the build can change it. Verdict `risk` when the code has an item that the approved spec does not approve:
- a secret, auth, a port or URL open to the internet, personal data;
- a static API key or personal access token, when the approved spec's `secrets` line names a different login method;
- deleting or overwriting data the tool did not make;
- a call to a paid API or cloud resource, or a paid dependency;
- a test that calls a real outside service.
Name each one under `risk` with `file:line`. `risk` wins over `findings`.

## Output
This replaces the reviewer's Return section. Write this JSON to the output path. Then reply with the same JSON.
```json
{"version":"<this file's version>","round":1,"verdict":"clean|findings|risk",
 "findings":[{"id":"F-1","where":"src/x.py:42","problem":"...","evidence":"..."}],
 "risk":[{"item":"paid service","where":"src/x.py:10","detail":"..."}],
 "still_open":["F-1"],
 "e2e":"<command and last output line>","test_output":"<last summary line>"}
```
Finding ids stay the same across rounds. Omit empty keys.
