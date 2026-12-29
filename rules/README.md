# rules: the texts and the contracts of the agents

| Path | What it is |
|---|---|
| `contracts.json` | For each mode of each agent: its level, its tools and why, its limits, what it gets and what it gives back. The adapter of the chosen provider (`skills/shipit/provider_<name>.py`) makes the start command from it. `providers.json` has the model of each level. |
| `modes/` | One text for each mode: the rules that only this mode has. |
| `parts/` | The rules that two or more modes share. A line `{{name}}` in a mode puts `parts/name.md` there. A line `{{skill:name}}` puts the section `## Rules` of that skill there. |
| `added/` | Texts that a script adds at the end of a mode, when a fact is true (`added` in the contract). |
| `files/` | Files that an agent opens only when its text says so. |
| `complete/` | What the agents get. `join.py` makes it from the other folders. Never edit it by hand. |

To change a rule:
1. Change the file in `modes/`, `parts/`, `added/` or `files/`.
2. Run `python3 rules/join.py`.
3. Raise the version of each changed mode in `contracts.json`, and add a CHANGELOG.md line.
4. Run `uv run --with pytest pytest -q tests/test_rules.py tests/test_contracts.py`.
