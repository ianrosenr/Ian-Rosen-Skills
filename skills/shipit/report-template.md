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
| result | clean after round 1 \| clean after round 1 (text fix) \| clean after round 2 \| clean after round 3 \| not clean \| andon |
| PR | #<n> \| no PR |
| CI checks | pass \| failed: <check names> \| not done after <n> s \| none (repo has no CI) \| no PR |
| plugin commit | <the name of the folder above `skills/` in the path of the shipit skill, when it is a commit sha> \| none |
| skill versions | implementer <v>, reviewer <v> (from their JSON), implementme <v> (from IMPLEMENTME.md) |
| agent types | irs:implementer, irs:reviewer \| general-purpose (fallback: <why>) |
| learn mode | on \| off |

## Task
<The plan.md line item, word for word, on one line that starts with `- [ ] T-<n>: `. Copy the `>` line of IMPLEMENTME.md with a command. Then one sentence: the goal of the item.>

## Outcome
- Review rounds: <1 | 2 | 3>.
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
<type: bug | missing test | security | naming | docs | out of scope. An open `wording` entry: type `docs`, fix `open (wording)`. No finding and no `wording` entry -> write only "none", with no table.>

## Deviations from the skill
<Each place where the run did not follow shipit, implementer.md or reviewer.md: what, and why. Or none.>

## Cost
<`R/cost.txt` up to the line "All context items", unchanged.>

Fluff judgement (from the "Fluff candidates" table only; each candidate above 5% of its agent's cache read, max 3):
- <agent, step>: keep: <why the agent needed it> | cut: <skill file, section, one-line change>

## Time
- Run: <start> to <end>, <minutes> min.

## Skill changes suggested
<For each finding, deviation and cut: cause, then the skill file, section and one-line change that would prevent it. Or none.>

## Next
<The next command for the owner.>
