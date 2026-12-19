# Shipit report: <repo> T-<n> <title>

<!-- Fixed headings, in this order, in every report. A section with nothing to say gets "none". Agents compare many reports by heading. -->

## Facts
| fact | value |
|---|---|
| repo | <owner/repo> |
| item | T-<n>: <title> |
| item type | code \| page \| infra |
| mode | build \| comments (PR #<n>) |
| date | <YYYY-MM-DD> |
| result | clean after round 1 \| clean after round 2 \| not clean \| andon |
| PR | #<n> \| no PR |
| CI checks | pass \| failed: <check names> \| not done after <n> s \| no PR |
| plugin commit | <sha> |
| skill versions | shipit <v>, implementer <v>, reviewer <v>, implementme <v> (from IMPLEMENTME.md) |
| agent types | irs:implementer, irs:reviewer \| general-purpose (fallback: <why>) |
| learn mode | on \| off |

## Task
<The plan.md line item, quoted word for word. Then one sentence: the goal of the item.>

## Outcome
- Review rounds: <1 | 2>.
- Andons (the implementer or reviewer stopped to ask): <count; each question in one line, or none>.
- Owner steps (the owner had to act during the run): <count; each in one line, or none>.
- Found outside this task (the implementer's `notes`): <count; each in one line with `file:line`, or none>.

## Steps
<One numbered line per step: what ran, the outcome, the evidence (commit sha, file in R, command output line).>

## Change size
| part | files | lines added | lines removed |
|---|---|---|---|
| src | | | |
| tests | | | |
| other (docs, config, lock, generated) | | | |

## Review findings
| id | round | type | finding (one line) | fix (commit) | miss_reason |
|---|---|---|---|---|---|
<type: bug | missing test | security | naming | docs | wording | out of scope. "none" if review 1 was clean.>

## Deviations from the skill
<Each place where the run did not follow shipit, implementer.md or reviewer.md: what, and why. Or none.>

## Cost
<The output of cost.py, unchanged.>

Fluff judgement (each fluff candidate above 5% of its agent's cache read, max 5):
- <agent, step>: keep: <why the agent needed it> | cut: <skill file, section, one-line change>

## Time
- Run: <start> to <end>, <minutes> min.
- Per agent: the minutes column in Cost.

## Skill changes suggested
<For each finding, deviation and cut: cause, then the skill file, section and one-line change that would prevent it. Or none.>

## Next
<The next command for the owner.>
