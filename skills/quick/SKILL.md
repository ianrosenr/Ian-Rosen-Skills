---
name: quick
description: 'Quick flow for small tools. One talk settles architecture, logistics, security and cost. Then fresh sessions build the tool, check it, write an architecture page and open one PR. The PR merges by itself when it is safe. It starts from a terminal: typed in Claude Code, `/irs:quick` only gives the command. args: "[what the tool does]"'
model: opus
disable-model-invocation: true
metadata:
  version: "2.0.1"
---

# quick

It settles a small tool with the owner, then builds it. Its rules are not in this file. The launcher `roles.py` starts a session with them. Do not do the steps yourself.

Reply only this, with the args of the user at the end of the command. Use the absolute path of the current folder.

Run this in a terminal, outside Claude Code:
```
cd <the current folder> && python3 <this skill's dir>/../shipit/roles.py quick <args>
```

## Where the rules are
| Topic | File |
|---|---|
| The talk | `rules/complete/quick-talk.md`, `spec-template.md` |
| The sessions after the talk | `rules/complete/quick-build.md`, `quick-fix.md`, `quick-check.md`, `quick-check-2.md`, `quick-page.md` |
| The steps between them, and the merge | `quick.py` |
