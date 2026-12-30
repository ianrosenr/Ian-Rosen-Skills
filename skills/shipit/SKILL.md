---
name: shipit
description: "Builds the ready items of plan.md, builds one IMPLEMENTME.md, or answers the review comments of a PR. shipit is a script, not a session: it starts the agents, checks what they return and opens the PRs. Typed in Claude Code, `/irs:shipit` only gives the command for a terminal. args: \"[PR#] [auto-merge on|off] [approve-plans on|off] [learn on|off] [edge-cases all|key|core] [flow all|key|core]\""
disable-model-invocation: true
metadata:
  version: "2.20.0"
---

# shipit

shipit is a Python script. No Claude session runs its steps. Do not do the steps yourself, and do not start the script.

Reply only this, with the args of the user at the end of the command. Use the absolute path of the current folder.

Run this in a terminal, outside Claude Code:
```
cd <the current folder> && python3 <this skill's dir>/roles.py shipit <args>
```

## Where the rules are
| Topic | File |
|---|---|
| How the owner uses shipit, each result and what to do | `docs/shipit.md` in the skills repo |
| The start, the settings | `ship.py`, `settings.py` |
| The wave, the end of a wave | `wave.py`, `wave_report.py`, `chunk_report.py` |
| The steps of a task that only the owner can do | `owner_guides.py` |
| The app of the owner: the lead agent, a chat for each item | `docs/home.md`, `home/` in the skills repo |
| Which tests to write, and how useful each kind is | `rules/parts/test-mix.md`, `test_value.py` |
| How the terminal looks | `terminal.py`, `board.py` |
| The build of one item, the comments of a PR | `build.py`, `rounds.py` |
| The security review of an item | `security_review.py`, `vendor/security-audit/` |
| The merge of an item PR, the merge of a plan PR | `automerge.py`, `plan_pr.py` |
| The rules of each agent | `rules/complete/`, made by `rules/join.py` |
| The model, the tools and the limits of each agent | `rules/contracts.json`, `contracts.py` |
| What a script finds before an agent starts | `plan_input.py`, `repo_checks.py`, `review_input.py` |
