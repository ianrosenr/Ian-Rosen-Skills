# The project files of an app

Each fact has one place. A copy can become false, so the skills write no copy. `skills/shipit/truth.py` checks that the files agree.

| File | What it holds | Who writes it |
|---|---|---|
| `AGENTS.md` | Rules for each change, the exact check commands, a short list "Always and never" with the D-n of each line, the layout, where to look. Each agent reads it whole. | architecture; the implementer adds the line of a new folder |
| `plan.md` | Vision, users, growth, non-goals, UI preferences, chunks and action items | grill, architecture, ready. shipit checks the items |
| `docs/decisions.md` | One row for each decision in force: the full rule of today | architecture; an implementer when a PR comment of the owner changes a decision |
| `docs/adr/` | One dated file for each decision: options and reasons. Its text is history. An ADR with a part `## Rules in force` also holds a long list of rules, and its row names that list | architecture |
| `docs/hosting.md` | Where it runs, who can reach it, deploy, data on disk | grill, architecture; the implementer of a deploy item |
| `docs/outside-systems.md` | Other repos and live systems: the command that reads the truth there. A fact only when no file holds it, with its date | architecture, ready |
| Folder `README.md` | What the folder offers now | the implementer |
| `docs/research/` | One file for each research, `<date>-<slug>.md` | research, grill, architecture |
| `docs/brain-dump.md` | The words of the owner | grill, architecture |

Rules:
- **A row** lets a planner obey the rule without the ADR: what is always done, what is never done, each limit with its number, each exception. It is one line with 4 cells and no `|` inside a cell.
- **The last column** is in the row of the newer decision: `replaces D-x`, `amends D-x`, `builds on D-x`, separated by `; `. A replaced decision has no row. Its ADR has the status `superseded by NNNN`.
- **A decision changes** -> change its row first. Then run `truth.py refs D-n`. It prints each line that can be false now. Correct these lines in the same commit.
- **A rule number** always has its ADR: `0035/R-1`.
- `docs/waves.html` and `architecture.svg` are made by a script.

`truth.py` runs in `/irs:ready`, after each implementer (`rounds.py`), in the review, and in the CI of a PR. Only a problem that main does not have stops a PR. An app without `docs/decisions.md` has the old layout (decisions in plan.md), and nothing is checked.
