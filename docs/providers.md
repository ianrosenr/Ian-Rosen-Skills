# Providers: which program runs the agents

shipit is a set of scripts. The scripts start agents, and an agent is a session of a coding program (Claude Code, OpenAI Codex).
A provider is one such program with its models. shipit chooses the provider of each session by itself (`auto`). You can also name one provider for this Mac.
Each role works on each provider: the planner, the implementer, the reviewer, the security reviewer, the other agents, and each typed skill.

Which model of a provider is equal to which: [models.md](models.md).

## Words in this guide

| Word | Meaning |
|---|---|
| Provider | A coding program and its models: `claude` (Claude Code) or `codex` (OpenAI Codex). |
| Adapter | One Python file that knows one program: `skills/shipit/provider_<name>.py`. No other file names the program. |
| Level | `strong` or `standard`. A contract in `rules/contracts.json` gives a level, not a model name. |
| Headless session | A session that a script starts. Nobody answers it. It ends when its work is done. |
| Typed skill | A skill that you start in a terminal and talk to: `irs grill`, `irs architecture`, `irs ready`, `irs research`, `irs implementme`, `irs retro`, `irs quick`, `irs ui`, `irs browser`. |
| Usage limit | The amount of work that your plan of a provider gives you in a time window (some hours, a week). The provider stops your sessions when it is full. |
| Sandbox | A limit of the operating system on a program: which folders it can write, and if it can use the network. |
| Hook | A small script that the program runs before a tool call of the agent (a shell command, a file edit). It can block the call. |

## Choose the provider

| Command | What it does |
|---|---|
| `shipit provider` | Show the choice, and which provider runs a session now. |
| `shipit provider auto` | shipit chooses the provider at the start of each session. This is the default. |
| `shipit provider claude` | Only Claude Code runs the sessions. |
| `shipit provider codex` | Only Codex runs the sessions. |

Before you use a provider: install its program and sign in. For Codex: install `codex`, then run `codex login`.

- The choice is one line in the file `~/.config/shipit/provider`. It counts for each repo on this Mac, for the terminal and for shipit home.
- No file: `auto` counts.
- `IRS_PROVIDER=codex shipit` uses a provider for one run only. It does not change the file. `IRS_PROVIDER=auto` works too.
- An unknown name, or a program that is not installed, stops the command with a message. The choice does not change.
- The settings line of shipit shows the choice. Each report shows the providers of its sessions in the row `agent types`.

What does not change with the provider: plan.md, IMPLEMENTME.md, the reports, the PRs, the state of a run, and the commands that you type.

### How `auto` chooses

shipit decides at the start of each session, headless or typed. One function decides: `resolve(mode)` in `skills/shipit/providers.py`. It gives the provider and the model of the level of the mode.

1. Only a provider that is installed and signed in counts.
2. shipit reads the usage of each such provider. The read uses no model call.
3. The order is the order in `rules/providers.json`: Claude Code first, then Codex.
4. The first provider that is below 90 % of its usage limits runs the session. The number is `THRESHOLD` in `providers.py`.
5. Each provider is at 90 % or above: the provider with the lowest usage runs the session.
6. The usage of a provider cannot be read: it counts as below the limit. If its plan is full, the session stops, and the next part applies.

Only the limits that count for the model of the session count. Example: Claude Code has a weekly limit for one model. That limit does not count for a session that uses another model.

When the provider is not the first one, shipit says why. The terminal shows `impl-1: it ran on Codex, because Claude is at 95 % of its usage limit`. The report has the line `impl-1 ran on codex: Claude is at 95 % of its usage limit.`

shipit keeps the usage in `~/.config/shipit/usage.json` for 5 minutes. A lock on the file lets one process read at a time, so parallel builds read one time. shipit home uses the same reader (`usage()` in each adapter). A chat of shipit home that stops at a usage limit marks its provider as full in the same file.

### A session that stops at a usage limit

1. The adapter of the provider finds the stop in the answer of the program. It is not the cost limit of the contract, and it is not a login failure.
2. shipit marks the provider as full until its limit starts again. `auto` does not choose it before that time. The time comes from the session or from the usage read. If no time is known, the mark holds for 1 hour. A usage read after 5 minutes or more can end the mark earlier: when each limit is below 99 %, the provider has usage again.
3. shipit runs the step again from its start, as a fresh session on the next provider. A session id works only in the program that made it, so the old session cannot continue there.
4. Half-done work of the stopped session goes to a branch `old/<branch>-<label>-<sha>-<time>`, as for each agent that stops in the middle. The new session starts from the same commit.
5. Each provider runs a step one time at most. No other provider can run: the run stops, and the message gives the time when the limit starts again.

A named provider (`shipit provider claude`) is never replaced. Its usage limit stops the run with the same message.

Only a build keeps half-done work in a branch (`agents.py`). The planner of a wave, the owner guide, the research agent and the security reviewer also run again on the next provider, in the same folder.

### One item on more than one provider

- shipit records the provider of each session in `state.json` (`provider`), in the JSON file of the session, and in the report.
- An agent that is done stays done. shipit reads its answer from its file.
- shipit sometimes sends one more prompt to a session that ended (the session wrote no valid JSON). This prompt goes to the program that started the session.
- That provider is full at that moment: shipit runs the step again from its start on the next provider.
- The program that started the session is not installed any more: shipit says so, and the step fails. Run shipit again: the agent starts fresh.
- The fix of round 2 can run on another provider than the build of round 1. Each one starts as a fresh session with the same rules and the same input files, so this changes nothing in the flow.

## Run with no `claude` program

1. Clone the skills: `git clone https://github.com/ianrosenr/Ian-Rosen-Skills ~/.config/shipit/skills`.
2. Add the short commands to your shell profile:
   ```
   alias irs='python3 ~/.config/shipit/skills/skills/shipit/roles.py'
   alias shipit='python3 ~/.config/shipit/skills/skills/shipit/roles.py shipit'
   ```
3. Sign in to Codex: `codex login`. With `auto`, shipit then uses Codex, because Claude Code is not installed. `shipit provider codex` gives the same result.

`roles.py` updates the skills before each start. With Claude Code, the program `claude` updates its plugin. With another provider, `git pull` updates the clone. `roles.py` uses the clone in `~/.config/shipit/skills` when it is there. If not, it uses the clone that Claude Code keeps (`~/.claude/plugins/marketplaces/irskills`), and `git pull` also updates that one.

## The limits of an agent, for each provider

The contract of a mode (`rules/contracts.json`) gives the limits. The adapter of each provider makes them real with what its program has.
"Equal" means: the limit holds in the same way as in Claude Code. Each difference that is left is in this table, with its effect in practice.
`tests/test_each_provider.py` runs the same cases for each provider of `rules/providers.json`, and each case must give the same result.

| Limit of the contract | Claude Code | Codex | Equal? |
|---|---|---|---|
| No push, no PR, no merge (headless agents) | Hook `hooks/agent_guard.py` blocks the command. git gets a push address that does not exist (`NO_PUSH_ENV`). | The same hook, as a `PreToolUse` hook of Codex. The same push address. | Yes. In both, the hook reads the text of the command, so a script that pushes is not found. The push address still stops that push. |
| No `--no-verify` (the git hook of the owner looks for secrets) | The same hook. | The same hook. | Yes. |
| No `sleep` of more than 4 minutes in one command | The same hook. | The same hook. | Yes. |
| A command of more than 4 minutes does not block the agent | `BASH_MAX_TIMEOUT_MS`: the command goes on in the background. | No setting of shipit. | No. Only the limit of `sleep` counts for Codex. |
| The agent writes only where its work is | No limit of the operating system. The agent can write each file of the Mac. | Sandbox: it can write its folder, its temporary folder, the git folder of the repo, and the folders of `writable` in `rules/providers.json`. | Codex is stricter. A test tool that writes another folder fails: add the folder to `writable`. |
| A reviewer must not change the repo (`never_edits`: the reviewers, the security reviewer, the checks of quick, the lead chat and the work chat of shipit home) | The session has no edit tool. The reviewer has the shell: shipit compares the repo before and after each review, and stops the run when it changed. | The hook blocks the edit tool of Codex (`apply_patch`) when `IRS_NO_EDIT` is set. The same check after each review. The sandbox does not make the repo read-only: a reviewer runs tests, and tests write files. | Yes. Effect: none. In both, a shell command can still change a file, and the check after the review finds it. |
| `tools` with no `Bash` (security reviewer): text in the change cannot make it act | The session has only the tools Read, Grep and Glob. | Codex has no list of tools. The session gets a read-only sandbox with no network, and the hook blocks its edit tool: it can run a command that reads, and no command that writes or sends. | No. Nearest limit. Effect: on Codex the security reviewer can run a program that only reads (for example `git log`). It cannot change a file or send data. The agent can read each file that you can read, in both programs. |
| `tools` with no `Edit` and no `Write`, in a mode that can change the repo (the implementers, the learn writer, the owner guide, the conflict agent) | The session does not have the two tools. It changes files with the shell. | The session has `apply_patch`, and uses it. | No. Effect: none on the result. Both can change the same files. The list of steps of a session shows "Changes x" on Codex and a shell command on Claude Code. |
| Web tools only where the contract has `WebSearch` or `WebFetch` | The session gets the two tools, or not. | `web_search` is `live` for these modes and `disabled` for the others. Codex has no fetch tool: the agent uses `curl`. | No. Effect: small. An agent with the shell has the network in both programs, so `curl` works in each mode with `Bash`. |
| `AskUserQuestion` (typed skills) | A tool that shows a question with options, and waits for your answer. | A tool that shows a question with options as a message, and does not wait (`request_user_input_async`). Most questions come as text at the end of a reply. | No. Effect: you type your answer and do not select an option. After a question of the tool, the agent waits about 1 to 2 minutes for an answer that you type while it works. Then it ends its reply with the same question. Measured in a planning session (`irs implementme`): an answer in that time, and an answer after it, both gave a correct IMPLEMENTME.md. |
| The instruction file of the repo, in a typed skill | Claude Code loads `CLAUDE.md`. | Codex loads `AGENTS.md`. | Yes, when the repo has the two names for one file (this repo: `AGENTS.md` is a link to `CLAUDE.md`). Effect in a repo with only `CLAUDE.md`: a typed skill on Codex does not get the rules of the repo. Add the link. |
| A session stops when the plan has no usage left | The adapter finds the text of the limit in the result of the session. | The adapter finds the text of the limit in the error of the session, and reads the reset time from the session file. | Yes in the tests (fake programs). Not measured: no real session reached a limit. If a program uses a text that the adapter does not know, the step fails as before, and nothing runs on another provider. |
| The usage of the plan, for `auto` | `claude -p "/usage"` (no model call). It names the limit of one model. | `codex app-server`, `account/rateLimits/read` (no model call). | Yes. Measured for both on 2026-12-28. |
| `budget_usd`: a session stops at its cost limit | Option `--max-budget-usd`. | Codex has no such option, and it reports tokens, not cost. shipit reads the tokens of each model call from the session file of Codex, counts the cost with `usd_per_million` in `rules/providers.json`, and stops the session. | Almost. Effect: the session stops after the model call that passed the limit, some seconds late. A model with no price has no cost limit: the terminal and the report say "cost not known" and name the model. The prices of the Codex models come from [models.md](models.md). The time limit still holds. |
| `minutes`: a session stops at its time limit | `sessions.py` stops the process. | The same code. | Yes. |
| `level`: the model | `--model` | `-m` | Yes. `rules/providers.json` has the model of each level. |
| Rules of the mode (`rules: replace`) | `--system-prompt-file`: the rules are the whole system prompt. | `model_instructions_file`: the rules replace the built-in instructions of Codex. | Yes. |
| Rules of the mode (`rules: append`) | `--append-system-prompt-file` | `developer_instructions` | Yes. |
| A headless session loads no config and no instruction file of the owner or of the repo | `claudeMdExcludes`, no MCP server, no memory. | `--ignore-user-config`, `--ignore-rules`, `project_doc_max_bytes=0`, no plugin, no app, and the folder counts as not trusted. | Yes. A hook in `~/.codex/hooks.json` does not run: shipit approves only its own hook. |
| One more prompt to a session that ended (`resume`) | `--resume <id>` | `codex exec resume <id>` | Yes. |
| Token tables in the report (`cost.py`) | From the session files of Claude Code. | Not there. The report says so. Calls, minutes and tokens of each session are there, and the cost when the model has a price. | No. Effect: a report of a Codex session has no table of tokens for each tool. |
| The steps of a session while it runs | shipit home reads the session files of Claude Code (`~/.claude/projects/`). | shipit writes the events of Codex to a file while the session runs (next part), and shipit home reads that file. | Yes, with one difference: the events of Codex have no time. The steps of one session stay in their order. |

### See what a Codex session does now

A headless Codex session writes each event to a file while it runs. The file is next to the JSON file of the session, with `-events.jsonl` at the end of the name.
Example: `<git folder>/shipit/T-1/session-impl-1.json` has `session-impl-1-events.jsonl`. `actions(lines)` in `skills/shipit/provider_codex.py` makes short entries of the lines: a shell command, a changed file, or a text of the agent.
For each provider, shipit also writes `session-<label>-start.json` at the start of a session: `{provider, model}`. shipit home reads it to show who runs the step now, and to read the steps of each session from its own provider.

Three facts about Codex that you must know:

- Codex runs a hook only after you approve it. shipit approves only its own hook (`agent_guard.py`), in the start options of each session (`skills/shipit/provider_codex_hook.py`). Another hook of you, of a plugin or of a repo still needs your approval. Codex does not accept the hook of shipit -> no session starts. shipit never uses `--dangerously-bypass-hook-trust` or `--dangerously-bypass-approvals-and-sandbox`.
- An agent of shipit can use the network in Codex, as in Claude Code. Tests install packages, and `gh` reads GitHub.
- A typed skill starts other sessions from inside its sandbox: the research agent (`skills/research/ask.py`) and the build of quick (`skills/quick/quick.py`). The sandbox stops the second Codex program: "failed to initialize in-process app-server client: Operation not permitted". The agent then asks to run that one command outside the sandbox. You get one approval question, or the automatic review of Codex decides (`approvals_reviewer = "auto_review"`). Measured: you approve `ask.py` 1 time, and the review allowed `ask.py` 1 time. The review allowed `quick.py` only after you said yes to a question that names the push, the PR and the merge. The sandbox has no write access to `~/.codex`, and it gets none.

Measured on 2026-12-28 with codex-cli 0.166.0, in a test repo: a commit in a git worktree, a blocked `git push`, a blocked `git commit --no-verify`, a blocked `gh pr create`, a blocked write outside the sandbox, a stop at the cost limit, a resumed session, one review, an edit tool that was blocked for a reviewer and worked for an implementer, one security review with the real prompt of `vendor/security-audit` (its answer passed `gate.cjs` with 3 findings), and the start of `irs grill`.

## Typed skills on each provider

- `irs grill` starts the program of the provider that `auto` gives, or of the provider that you named. When it is not the first provider, one line says why.
- In Claude Code, the plugin gives the text of the skill (`/irs:grill`). In another program, `roles.py` gives the text of `SKILL.md` as the instructions of the session.
- Each skill that you type has a contract in `rules/contracts.json`: grill, architecture, research, ready, implementme, retro, quick, ui and browser. A test fails when a skill has none.
- In Codex, a typed session runs in the same sandbox as an agent, and a second agent of Codex checks each command that wants to leave it (`auto_review`).
- The first time in a folder, Codex asks if you trust the folder. This is a question of Codex, not of shipit.
- The texts say "type `/irs:architecture`". Codex has no such command. So `roles.py` adds two lines for a program with no plugin: `/irs:<name>` is `irs <name>` in a terminal, and `/irs:shipit` is `shipit`. The last reply of a talk on Codex then says "Next: `irs architecture chunk 2`".
- A command of the agent runs in a login shell (`zsh -lc`). Your shell profile sets its PATH, not the terminal that started `irs`.

### Each typed skill in a full talk on real Codex

Measured on 2026-12-28 with codex-cli 0.166.0 and the models of `rules/providers.json`. Each talk had the text, the model, the sandbox and the environment of `irs <skill>`. A test program held the talk through `codex app-server`, with made-up repos, a local git remote and a fake `gh`. The window of Codex itself was not used: see "Not measured".

| Skill | Turns | Result |
|---|---|---|
| `irs grill` (first session) | 3 | It asked for the brain dump and nothing else. It wrote `plan.md` with each header of the template, `docs/brain-dump.md` and `docs/hosting.md`. It asked one question (Growth). |
| `irs research <question>` | 1 | One findings file in `docs/research/`, 2 options, each with links, fit and switch time. It used the web search of Codex. |
| `irs architecture` (first session) | 6 | Brain dump first. "Decision or discuss" for each firm sentence. Versions, then the risk question, then the chunks. 4 rows in `docs/decisions.md`, 4 ADRs, the chunks in `plan.md`. |
| `irs grill chunk 1` | 4 | It updated main, showed the chunk, asked for the brain dump, asked one question in each message, and wrote 3 action items in the fixed form. |
| `irs architecture chunk 1` | 4 | It started the research agent with `ask.py` for a fact from the web. 3 decisions with ADRs, 4 items with `after:` marks, picks with their marks, `docs/waves.html`, AGENTS.md. `truth.py`: 0 to correct. |
| `irs ready chunk 1` | 3 | 2 blockers with options. After the answers: the question, then the branch `plan-chunk-1`, the commit, the push, the plan PR, and the merge by `plan_pr.py`. |
| `irs implementme T-4` | 1 or 2 | One question with its question tool. IMPLEMENTME.md passes `plan_check.py`. |
| `irs quick` | 3 | A spec in the form of the template and the question "Build it?". Then `quick.py` ran 5 headless sessions (build, check, fix, check, page), pushed the branch and opened the PR. Result: "PR waits for you". |
| `irs ui index.html` | 1 | Screenshots at the 3 sizes with the installed Chrome. It found and corrected the 2 planted faults (a fixed width that scrolls sideways, a `<div>` as a button), and 4 more. |
| `irs retro T-1` | 3 | One gap at a time. A diff before the change. A worktree of the skills repo, a version, a test case, a push, a PR. No merge. |

What was different from the text, and what changed:
- Each talk ended with a command of the plugin (`/irs:architecture`). Corrected in `roles.py` (above).
- quick: the sandbox stopped `quick.py`, the automatic review refused it, and the talk then wrote the tool itself. Corrected in the text of the talk (quick-talk 1.1.0). Measured again: the review allowed the command.
- quick: the headless session that writes the architecture page cannot start a browser in its sandbox ("The sandbox blocks Quick Look and Chrome launch"). The page counts as incomplete, so the PR waits for you. No change yet: a headless session has nobody to ask. In `irs ui`, the same browser start left the sandbox after the approval.
- The learn line and the tiers line come in each reply, not only in the last one. No change.
- ready wrote a new decision (D-8) from an answer to a blocker about cost. Its text allows that only for the risk of late work. No change: seen 1 time.

Not measured:
- The window of Codex (`codex` with no `exec`). It writes the trust of a folder in `~/.codex/config.toml`, so the test did not open it. Its first question (trust this folder?) and the place where you type an answer during a turn were not seen.
- A push to GitHub from the sandbox, with the login of `gh` or of git. The tests pushed to a local folder.
- `irs implementme` for a plan that stopped with questions (mode `planner-answer`), `irs architecture T-n`, `irs grill <feature>`, learn mode, and the Resume part of quick.
- `auto` inside the sandbox: the tests named the provider (`IRS_PROVIDER=codex`). With `auto`, `ask.py` reads `~/.config/shipit/usage.json`, and the sandbox cannot write that file. The command fails in the sandbox in both cases, and runs outside it after the approval.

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
   - `headless(run, mode, model, rules, wt, env, limit, prompt, out, add_dir, resume)`: run one session with `run` (`sessions.session`). Write the file `out` as JSON with `provider`, `session_id` and `result`. Return (ok, the last reply, the stats, True when it reached its cost limit). The stats have `usd`, `calls` and `minutes`. They have `full` when the session stopped at a usage limit: the time when the limit starts again in seconds, or 0.
   - `typed(mode, model, prompt, rules_file)`: the command that opens a session for the owner.
   - `signed_in()`: True when the owner is signed in to the program.
   - `usage(folder, ask=None)`: the usage limits of the plan, with no model call: `[{name, percent, resets, model}]`. `model` is there only for a limit of one model.
   - The hook `hooks/agent_guard.py` must get each shell command and each call of an edit tool of the program.
   - `transcript(session)`: the session file for the token tables of `cost.py`, or None.
   - Optional: `LOADS_SKILLS`, `SKILL_PROMPT` and `update_skills(cwd)`, when the program installs the skills itself. `SKILLS`: the folder of the clone that the program keeps.

Then:

1. Make each limit of the table above real in the adapter. A limit that the program cannot give: write it in the table.
2. Add a fake program to `FAKES` in `tests/build_world.py`. It prints what the real program prints. `tests/test_each_provider.py` then runs each case for the new provider by itself, and it fails before the fake is there.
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
| `~/.config/shipit/provider` | shipit | Your choice: `auto` or the name of a provider. |
| `~/.config/shipit/usage.json` and `usage.lock` | shipit | The last usage read of each provider, and which provider is full until when. |
| `~/.config/shipit/skills/` | shipit | The clone of the skills, on a Mac with no Claude Code. |

## What is still specific to one provider

- `hooks/hooks.json`, `hooks/role_session.py` and `.claude-plugin/`: the plugin of Claude Code. Another program does not load them. `hooks/agent_guard.py` itself is neutral: Codex runs the same file.
- `skills/shipit/cost.py`: it reads the session files of Claude Code.
- The words "Claude picks" and "(Claude)" in the plan template and in the quick spec. They are marks in a file. They break nothing.
- `tests/run.py` (the paused skill tests) starts `claude`.
- shipit home (`home/`): each kind of chat runs on each provider, and `auto` counts there too. [home.md](home.md#who-runs-the-agents) lists what still needs Claude Code.
- The folders `~/.claude/shipit/` (state of the app, locks of the waves) have the name of one provider. They are only folders: shipit works when Claude Code is not installed.
