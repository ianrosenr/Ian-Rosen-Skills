# Shipit report: <repo> T-<n> <title>

<!-- run_report.py writes this report. work_report.py uses the same headings for a work chat, with the title `# Work report: <repo> work-<n> <title>` and one more heading, `## Notes of the chat`, before `## Cost`. -->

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
| CI checks | pass \| failed: <check names> \| not done after <n> s \| not started: the PR has a conflict with main \| none (repo has no CI) \| no PR |
| plugin commit | <the name of the folder above `skills/` in the path of the shipit skill, when it is a commit sha> \| none |
| skill versions | <each mode that ran, with the version of its contract in rules/contracts.json>, implementme <v> (from IMPLEMENTME.md) |
| agent types | headless sessions of <the provider that ran them, for example Claude>, each with the contract of its mode in rules/contracts.json |
| learn mode | on \| off |

## Task
<The plan.md line item, word for word, on one line that starts with `- [ ] T-<n>: `. Copy the `>` line of IMPLEMENTME.md with a command. Then one sentence: the goal of the item.>

## Outcome
- Review rounds: <1 | 2 | 3>.
- Andons (the implementer or reviewer stopped to ask): <count; each question in one line, or none>.
- Owner steps (the owner had to act during the run): <count; each in one line, or none>.
- Found outside this task (`notes` of the planner, the implementer and the reviewer): <count; each in one line with `file:line`, or none>.

### Value of the tests
<One line for each test that failed: `- <unit | integration> | <real bug | old test | test fault | flaky> | <test> | <cause>`. Then one line for each bug that only a review found: `- missed bug <id> | would show it: <unit | integration | none>`. Or none.>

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
<miss_reason starts with `the task named the case:` or `the task did not name the case:` when the reviewer of the fix said it. type: bug | missing test | security | naming | docs | out of scope. A work report shows a security finding only as `security finding (text not in the report), class: <CWE-n or not known>`. No finding -> write only "none", with no table.>

## Deviations from the skill
<Each place where the run did not follow shipit or the rules of an agent: what, and why. Or none.>

## Cost
<One row per session with its usd, calls and minutes. Then `R/cost.txt` up to the line "All context items", unchanged.>

Fluff judgement: not judged by the run. The daily report review reads the "Fluff candidates" table.

## Time
- Run: <start> to <end>, <minutes> min.

## Skill changes suggested
<none. The daily report review looks for the causes and suggests the changes.>

## Next
<The next command for the owner.>
