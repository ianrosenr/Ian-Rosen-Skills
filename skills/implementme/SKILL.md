---
name: implementme
description: 'Writes IMPLEMENTME.md, the exact plan of one item of plan.md: the smallest complete change, each file that it must reach, the code to reuse and the tests. Or it asks you the open questions of such a plan. It starts from a terminal: typed in Claude Code, `/irs:implementme` only gives the command. args: "[T-n] [plan=<path>] [learn on|off]"'
model: opus
disable-model-invocation: true
metadata:
  version: "2.0.0"
---

# implementme

It plans one item with the owner. Its rules are not in this file. The launcher `roles.py` starts a session with them. Do not do the steps yourself.

Reply only this, with the args of the user at the end of the command. Use the absolute path of the current folder.

Run this in a terminal, outside Claude Code:
```
cd <the current folder> && python3 <this skill's dir>/../shipit/roles.py implementme <args>
```

## Where the rules are
| Topic | File |
|---|---|
| The rules of the planning session | `rules/complete/planner-hand.md`, `planner-answer.md` (only the open questions), `planner-wave.md` (started by shipit) |
| What the script does before the session | `../shipit/plan_hand.py`, `plan_input.py` |
| The check of the plan | `../shipit/plan_check.py` |
| How many questions, the form of a question, learn mode | `tiers.md`, `asking.md`, `learn.md` |
