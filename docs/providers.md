# Providers: which program runs the agents

shipit is a set of scripts. The scripts start agents, and an agent is a session of a coding program (Claude Code, OpenAI Codex).
A provider is one such program with its models. You choose one provider for this Mac. You can change it with one command.

Which model of a provider is equal to which: [models.md](models.md).

## Words in this guide

| Word | Meaning |
|---|---|
| Provider | A coding program and its models: `claude` (Claude Code) or `codex` (OpenAI Codex). |
| Adapter | One Python file that knows one program: `skills/shipit/provider_<name>.py`. No other file names the program. |
| Level | `strong` or `standard`. A contract in `rules/contracts.json` gives a level, not a model name. |
| Headless session | A session that a script starts. Nobody answers it. It ends when its work is done. |
| Typed skill | A skill that you start in a terminal and talk to: `irs grill`, `irs architecture`, `irs ready`, `irs research`, `irs implementme`, `irs retro`, `irs quick`. |
| Sandbox | A limit of the operating system on a program: which folders it can write, and if it can use the network. |
| Hook | A small script that the program runs before each shell command of the agent. It can block the command. |

## Change the provider

1. Install the program of the provider and sign in. For Codex: install `codex`, then run `codex login`.
2. Run `shipit provider codex`.
3. Run `shipit provider` to see the choice.

To go back, run `shipit provider claude`.

- The choice is one line in the file `~/.config/shipit/provider`. It counts for each repo on this Mac, for the terminal and for shipit home.
- No file: the default counts (`default` in `rules/providers.json`, now `claude`). Then all works as before.
- `IRS_PROVIDER=codex shipit` uses a provider for one run only. It does not change the file.
- An unknown name, or a program that is not installed, stops the command with a message. The choice does not change.
- The settings line of shipit shows the provider. Each report shows it in the row `agent types`.

What changes after `shipit provider codex`: each new agent runs in Codex. This applies to the planner, the implementer, the reviewer, the security reviewer, the learn writer, the research agent, the quick agents, the conflict agent and the owner guide. Each typed skill opens Codex.

What does not change: plan.md, IMPLEMENTME.md, the reports, the PRs, the state of a run, and the commands that you type.

### A run that is open when you change the provider

- An agent that is done stays done. shipit reads its answer from its file.
- A new agent runs on the new provider.
- shipit sometimes sends one more prompt to a session that ended (the session wrote no valid JSON). This prompt goes to the program that started the session. shipit records the provider of each session in `state.json` (`provider`), and in the JSON file of the session.
- The program that started the session is not installed any more: shipit says so, and the step fails. Run shipit again: the agent starts fresh on the new provider.

## Run with no `claude` program

1. Clone the skills: `git clone https://github.com/ianrosenr/Ian-Rosen-Skills ~/.config/shipit/skills`.
2. Add the short commands to your shell profile:
   ```
   alias irs='python3 ~/.config/shipit/skills/skills/shipit/roles.py'
   alias shipit='python3 ~/.config/shipit/skills/skills/shipit/roles.py shipit'
   ```
3. Run `shipit provider codex`.

`roles.py` updates the skills before each start. With Claude Code, the program `claude` updates its plugin. With another provider, `git pull` updates the clone. `roles.py` uses the clone in `~/.config/shipit/skills` when it is there. If not, it uses the clone that Claude Code keeps (`~/.claude/plugins/marketplaces/irskills`), and `git pull` also updates that one.

## The limits of an agent, for each provider

The contract of a mode (`rules/contracts.json`) gives the limits. The adapter of each provider makes them real with what its program has.
"Equal" means: the limit holds in the same way as in Claude Code. Read the rows that are not equal before you change the provider.

| Limit of the contract | Claude Code | Codex | Equal? |
|---|---|---|---|
| No push, no PR, no merge (headless agents) | Hook `hooks/agent_guard.py` blocks the command. git gets a push address that does not exist (`NO_PUSH_ENV`). | The same hook, as a `PreToolUse` hook of Codex. The same push address. | Yes. In both, the hook reads the text of the command, so a script that pushes is not found. The push address still stops that push. |
| No `--no-verify` (the git hook of the owner looks for secrets) | The same hook. | The same hook. | Yes. |
| The agent writes only where its work is | No limit of the operating system. The agent can write each file of the Mac. | Sandbox: it can write its folder, its temporary folder, the git folder of the repo, and the folders of `writable` in `rules/providers.json`. | Codex is stricter. A test tool that writes another folder fails: add the folder to `writable`. |
| A reviewer must not change the repo | The reviewer has the shell. shipit compares the repo before and after each review, and stops the run when it changed. | The same check. The sandbox does not make the repo read-only: a reviewer runs tests, and tests write files. | Yes, the same check. |
| `tools` with no `Bash` (security reviewer): text in the change cannot make it act | The session has only the tools Read, Grep and Glob. | Codex has no list of tools. The session gets a read-only sandbox with no network: it can run a command that reads, and no command that writes or sends. | No. Nearest limit. The agent can read each file that you can read, in both programs. |
| `tools` with no `Edit` and no `Write` | The session does not have the two tools. | Codex always has its own tool that changes files. | No. This limit saved tokens in Claude Code. It is no safety limit. |
| Web tools only where the contract has `WebSearch` or `WebFetch` | The session gets the two tools, or not. | `web_search` is `live` for these modes and `disabled` for the others. Codex has no fetch tool: the agent uses `curl`. | No. An agent with the shell has the network in both programs, so `curl` works in each mode with `Bash`. |
| `AskUserQuestion` (typed skills) | A tool that shows a question with options. | No such tool. The agent asks in text. | No. The texts say "your question tool (you have none -> in text)". |
| `budget_usd`: a session stops at its cost limit | Option `--max-budget-usd`. | Codex has no such option, and it reports tokens, not cost. shipit reads the tokens of each model call from the session file of Codex, counts the cost with `usd_per_million` in `rules/providers.json`, and stops the session. | Almost. The session stops after the model call that passed the limit, some seconds late. A model with no price has no limit: the report says "cost not known" and names the model. |
| `minutes`: a session stops at its time limit | `sessions.py` stops the process. | The same code. | Yes. |
| `level`: the model | `--model` | `-m` | Yes. `rules/providers.json` has the model of each level. |
| Rules of the mode (`rules: replace`) | `--system-prompt-file`: the rules are the whole system prompt. | `model_instructions_file`: the rules replace the built-in instructions of Codex. | Yes. |
| Rules of the mode (`rules: append`) | `--append-system-prompt-file` | `developer_instructions` | Yes. |
| A headless session loads no config and no instruction file of the owner or of the repo | `claudeMdExcludes`, no MCP server, no memory. | `--ignore-user-config`, `--ignore-rules`, `project_doc_max_bytes=0`, no plugin, no app, and the folder counts as not trusted. | Yes, with one open point: a file `~/.codex/hooks.json` of the owner can still run. This was not tested. |
| One more prompt to a session that ended (`resume`) | `--resume <id>` | `codex exec resume <id>` | Yes. |
| Token tables in the report (`cost.py`) | From the session files of Claude Code. | Not there. The report says so. Cost, calls and minutes of each session are there. | No. |

Three facts about Codex that you must know:

- shipit starts Codex with `--dangerously-bypass-hook-trust`. Codex runs a hook only after you approve it by hand in its window, and a headless session has no window. This option runs the one hook that shipit gives (`agent_guard.py`). shipit never uses `--dangerously-bypass-approvals-and-sandbox`.
- An agent of shipit can use the network in Codex, as in Claude Code. Tests install packages, and `gh` reads GitHub.
- The research agent of a typed skill (`skills/research/ask.py`) starts a second Codex session from inside the sandbox of the first one. This was not tested. Codex can ask you to allow that command.

Measured on 2026-12-28 with codex-cli 0.166.0, in a test repo: a commit in a git worktree, a blocked `git push`, a blocked `git commit --no-verify`, a blocked `gh pr create`, a blocked write outside the sandbox, a stop at the cost limit, a resumed session, and one review.

## Typed skills in another provider

- `irs grill` starts the program of the chosen provider. In Claude Code, the plugin gives the text of the skill (`/irs:grill`). In another program, `roles.py` gives the text of `SKILL.md` as the instructions of the session.
- In Codex, a typed session runs in the same sandbox as an agent, and Codex asks you before a command leaves it (`-a on-request`).
- The texts still say "type `/irs:shipit`". In a terminal that is `shipit`, and `/irs:grill` is `irs grill`.
- A typed skill on Codex is not tested in real use. The tests check its start command only.

## Add a provider

A new provider needs two things. No other file changes.

1. One entry in `rules/providers.json`:
   - `name`: the name that the owner reads.
   - `program`: the command of the program.
   - `models`: the model of `strong` and of `standard`.
   - `usd_per_million`: `{model: {input, cached, output}}`, only when the program reports tokens and no cost.
2. One adapter `skills/shipit/provider_<name>.py` with:
   - `NAME`: the key in `rules/providers.json`.
   - `MARK`: a text that the command of each headless session has. `run_lock.py` finds a session that outlived its run with it.
   - `env(mode)`: what the environment of a session gets for this program.
   - `headless(run, mode, rules, wt, env, limit, prompt, out, add_dir, resume)`: run one session with `run` (`sessions.session`). Write the file `out` as JSON with `provider`, `session_id` and `result`. Return (ok, the last reply, the stats, True when it reached its cost limit). The stats have `usd`, `calls` and `minutes`.
   - `typed(mode, prompt, rules_file)`: the command that opens a session for the owner.
   - `transcript(session)`: the session file for the token tables of `cost.py`, or None.
   - Optional: `LOADS_SKILLS`, `SKILL_PROMPT` and `update_skills(cwd)`, when the program installs the skills itself. `SKILLS`: the folder of the clone that the program keeps.

Then:

1. Make each limit of the table above real in the adapter. A limit that the program cannot give: write it in the table.
2. Add a fake program to `tests/build_world.py`, and the cases of `tests/test_providers.py` for it.
3. Run one small real session in a test repo with `IRS_PROVIDER=<name>`: a commit, a review, and a push that must fail.

`gemini` is not there. Its program was not installed when this was written.

## Folders that keep their place

These folders are under `~/.claude`. shipit made them before it had providers. They hold running work, so they do not move. They are folders of shipit, not of Claude Code, and each provider uses them.

| Folder or file | What it holds |
|---|---|
| `~/.claude/shipit/waves/` | One lock file for each GitHub repo, so only one wave runs for a repo. |
| `~/.claude/shipit/home/` | The state of shipit home. |
| `~/.claude/shipit/repos.txt` | The repos that you added to shipit home. |
| `~/.claude/shipit-split/` | A request of `ahead.py` to open a second pane. |

These belong to one program:

| Folder or file | Program | What it holds |
|---|---|---|
| `~/.claude/plugins/` | Claude Code | The installed skills. |
| `~/.claude/projects/` | Claude Code | The session files. `cost.py` and shipit home read them. |
| `~/.codex/sessions/` | Codex | The session files. shipit reads the tokens of a running session there. |
| `~/.config/shipit/provider` | shipit | Your choice of the provider. |
| `~/.config/shipit/skills/` | shipit | The clone of the skills, on a Mac with no Claude Code. |

## What is still specific to one provider

- `hooks/hooks.json`, `hooks/role_session.py` and `.claude-plugin/`: the plugin of Claude Code. Another program does not load them. `hooks/agent_guard.py` itself is neutral: Codex runs the same file.
- `skills/shipit/cost.py`: it reads the session files of Claude Code.
- The words "Claude picks" and "(Claude)" in the plan template and in the quick spec. They are marks in a file. They break nothing.
- `tests/run.py` (the paused skill tests) starts `claude`.
- shipit home (`home/`): see [home.md](home.md).
