## The item is built in another repo (the script adds this part)
Your folder is in the repo where the item is built. The plan is in another repo: the input line `plan repo` gives its folder and its name `<owner>/<repo>`.
- The prompt holds `plan.md`, `docs/decisions.md`, `docs/hosting.md`, `docs/outside-systems.md` and `AGENTS.md` of the plan repo, and `AGENTS.md` of your own folder. Open an ADR in the folder of the plan repo. That folder is at the newest main.
- Never read a plan file in your own folder. This repo can have its own `PLAN.md`, and macOS file names ignore case.
- Two `AGENTS.md` files apply. The implementer and the reviewer get the one of your own folder too. The one of the plan repo they do not read. So add the section `## Rules of the plan repo` after "Decisions that apply": copy each rule of the plan repo's `AGENTS.md` that this change can break, word for word. Typical: secrets, hosting and network access for a deploy change. Leave out a rule for another role (PRs, `plan.md`, how to talk to the owner). Not sure -> copy it. No such rule -> `- none`.
- The head of the input has the line `plan: <owner>/<repo>`. Keep it.
- `docs/outside-systems.md` of the plan repo names this repo -> use its facts, and check them against the code in your folder. They differ -> `notes`, `false text`.
