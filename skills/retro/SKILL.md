---
name: retro
description: 'Optional: the daily report review handles most misses. Talk through what went wrong in a run of shipit, then correct the skills in the Ian-Rosen-Skills repo and open a PR there. It starts from a terminal: typed in Claude Code, `/irs:retro` only gives the command. args: "[T-n]"'
model: opus
disable-model-invocation: true
metadata:
  version: "2.0.0"
---

# retro

It finds with the owner why a run went wrong, and corrects the skills. Its rules are not in this file. The launcher `roles.py` starts a session with them. Do not do the steps yourself.

Reply only this, with the args of the user at the end of the command. Use the absolute path of the current folder.

Run this in a terminal, outside Claude Code:
```
cd <the current folder> && python3 <this skill's dir>/../shipit/roles.py retro <args>
```

The rules: `rules/complete/retro.md`.
