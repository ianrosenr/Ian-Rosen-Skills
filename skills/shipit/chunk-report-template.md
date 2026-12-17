# Chunk report: <repo> chunk <N> <name>

<!-- Fixed headings, in this order, in every chunk report. A section with nothing to say gets "none". Agents compare chunk reports to tune the chunk size (2-10 items, plan commit reviewable in about one hour). -->

## Facts
| fact | value |
|---|---|
| repo | <owner/repo> |
| chunk | <N>: <name> |
| items | <count of PR items>; owner tasks: <count> |
| plan | carried by PR #<n> (commit `Plan: chunk <N> ready`; an old repo: plan PR #<n>): <files> plan files, <lines added> lines added; open <hours> h from created to merged |
| decisions | <count of D-n with `chunk: <N>`>; ADRs: <count> |
| plan commit to last item PR | <YYYY-MM-DD> to <YYYY-MM-DD> |

## Items
| item | PR | src+tests lines | review rounds | findings | cache read | agent minutes | headless sessions $ (implementme + shipit) |
|---|---|---|---|---|---|---|---|
<One row per item, from each item's `.git/shipit/T-<n>/report.md` (Change size, Outcome, Review findings, Cost total, Time). Headless sessions: `total_cost_usd` of `wave-implementme.json` + `wave-shipit.json` in the same folder; an item built by hand -> `not recorded`. Re-runs: one row each. A value the report does not have -> `not recorded`.>
| total | | | | | | | |

## Size check
- Items per chunk: <count>. In 2-10: yes | no.
- Largest item: T-<n>, <lines> lines. Under 400: yes | no.
- Items that finished one feature together (merge candidates): <list, or none>.
- Plan PR size: <files, lines, decisions>. The owner's review time, if the owner said it: <minutes | not recorded>.

## Lessons for chunk size
<One line each: was the chunk too big, too small or right, and the evidence (rows above). Or none.>
