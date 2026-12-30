# Token management

This file records how the skills keep token cost low, the measurements behind each decision, and ideas that we did not build yet. Read it before you change a model, a cache setting or the way shipit starts sessions.

## Models

Each mode has a level in `rules/contracts.json`, and `rules/providers.json` has the model of that level, so no step depends on the user's default model. This page has the measurements with Claude Code. Until 2026-12-28 each skill named its model in its frontmatter (`model:`). A test showed that frontmatter `model:` also applies in a headless `claude -p` session (2026-12-08).

| Step | Model | Why |
|---|---|---|
| `/irs:grill`, `/irs:architecture` | Opus | They write the plan and the decisions. A wrong `after:` mark can break `main`. |
| `/irs:ready` | Opus | The user's yes here approves the chunk for wave mode. |
| `/irs:implementme` (typed) | Opus | The owner is present and answers the gaps. The decision of 2026-12-28 is only about waves. |
| Wave planner (headless, `planner-wave`) | Sonnet | Owner, 2026-12-28: "I want sonnet to write the instructions now as well for shipit waves". See the risk below. |
| `/irs:retro` | Opus | It finds why a skill failed and edits the skills. |
| `/irs:research` and the research agent of grill and architecture | Sonnet | Many web reads. The user checks the findings in architecture. |
| `/irs:shipit` (build, comment and wave mode) | none | Since shipit 2.0.0 a script does the steps. Before, a Sonnet session did them. |
| Learn writer | Sonnet | It writes the `## Learn` section of a PR, only in learn mode. |
| Implementer | Sonnet | It follows an exact IMPLEMENTME.md. |
| Reviewer | Opus | It is the safety net. |
| Work chat of shipit home (home-work) | Sonnet | It writes short instructions. The Opus reviews check the work. A safe change gets no review. Owner, 2026-12-28. |
| Conflict agent of shipit home (conflict) | Sonnet | It corrects what is clear, and asks the owner about a real decision. Owner, 2026-12-28. |
| Security agent | Opus | It looks for holes that the reviewer missed. |

The owner chose these on 2026-12-08, and Sonnet for the wave planner on 2026-12-28. `rules/contracts.json` has the model of each agent. grill, architecture, research and ready have it in their frontmatter.

Known risk of the wave planner on Sonnet: its gap check is the only check before the build in wave mode. `plan_check.py` checks the form, the file paths and that each named decision is in force. It cannot find a gap. Nobody compared Sonnet with Opus for this step.

The skills use the aliases `sonnet` and `opus`. Claude Code maps each alias to the newest model of its line. Since 2026-12-21 they map to Sonnet 5.6 and Opus 5.6 (test: `claude -p --model sonnet` on 2026-12-22 answered as `claude-sonnet-5-6`). A new model release needs no edit here.

### Effort

Each session runs at effort `medium`. The owner wants `medium` (2026-12-22).
- Source: `"effortLevel": "medium"` in the owner's `~/.claude/settings.json`. The Claude Code default for Opus 5.5 and later and Sonnet 5.5 and later is also `medium`.
- No skill or agent sets `effort` in its frontmatter, and no script passes `--effort`.
- The Claude API default for Sonnet changed from `high` (5.5) to `medium` (5.6). This does not change Claude Code: it used `medium` for Sonnet 5.5 too.

### Reviewer replay: Sonnet 5.6 against Opus 5.6 (2026-12-22)

Question: can the reviewer subagent move from Opus to Sonnet 5.6? Answer: no. Keep Opus.

Method:
- 10 items with a round-1 bug or security finding and a run dir on disk: info-collector T-7, T-19, T-54, T-64, T-67; content-studio T-5, T-38, T-64; pipeline-templates T-54, T-55. They have 17 known bugs (the Opus 5.5 findings).
- Each item: a detached worktree at the head of round 1, `base` from `R/base`, `R/start.txt` or the implementme end time. Each diff size matched the report.
- One headless round-1 review per item: `claude -p --agent irs:reviewer --model <m> --tools Read,Bash --permission-mode auto`, with the current `reviewer.md` (1.22.0).
- Sonnet 5.6 on all 10 items. Opus 5.6 only on the 4 items where Sonnet missed a bug.

| | Sonnet 5.6 | Opus 5.6 |
|---|---|---|
| 10 items | 11 of 17 bugs | not run |
| The 4 items with a Sonnet miss | 4 of 10 | 9 of 10 |
| Cost per review on those 4 items | about $0.65 | about $1.03 |

- Sonnet missed: two holes in the CI security check (a second `no-new-privileges:false`; a root lifecycle hook), a failed way-back unit that blocks later runs, the 1-minute timer accuracy, and Claude output that leaves a job on `running`. Opus 5.6 found all five.
- Both missed the `.` / `..` subtopic path (rated low severity in the first review).
- Each Sonnet review called the Opus advisor about two times (see below). So 11 of 17 is Sonnet with Opus help.
- Limits: one run for each model and item. Opus ran only on the hard items, so 9 vs 4 makes the gap look larger. The answer key is from Opus 5.5. Sonnet also reported new problems that nobody checked (for example, bytes after the gzip stream escape the 5 MiB cap in info-collector T-54).
- Cost of the test: $10.78.

### Security agent: test on old items (2026-12-26)

Question: does the diff review of Cloudflare's security-audit skill find holes that the reviewer missed, and what does it cost? Answer: yes, for about $0.26 per item.

Method: the 10 items of the reviewer replay above, at the commit of round 1, with no git history. One session per item: Opus 5.6, tools Read, Grep and Glob. Also one merged chunk as a whole (info-collector chunk 9).

| | 10 items | 1 chunk |
|---|---|---|
| Cost | $0.15 to $0.46 each, $2.65 in total | $0.46 |
| Minutes | 0.4 to 1.4 each | 1.3 |
| Findings | 21 | 1 |

- It found 4 of the 5 known security holes. It missed the `.` / `..` subtopic path (content-studio T-5).
- 16 findings were new: 3 proven by a test, 2 confirmed in the code, 1 real but small, 1 wrong, 1 already accepted in a comment, 8 not checked.
- Why each item and not each chunk: the chunk session did not report the gzip hole of T-54, which was still in the chunk. A finding before the merge also needs no new PR.
- Why each severity goes to the implementer: only 1 of the 21 findings was `high`. The owner wants no open findings in the PR (2026-12-26).
- Limits: one run for each item. The newest reviewer did not run on the same items.

### Advisor

The advisor is off in each session (owner, 2026-12-22). `"CLAUDE_CODE_DISABLE_ADVISOR_TOOL": "1"` in the `env` of the owner's `~/.claude/settings.json` turns it off. No repo sets `advisorModel`, and `new-repo` does not add it.

Before: `"advisorModel": "opus"` gave each session and subagent an Opus advisor. Only the headless shipit session had it off (`roles.py`). In about 150 recent shipit transcripts: the Opus implementme sessions called it about 3 times each, the Opus reviewer about 1 time each, and the Sonnet implementer 4 times in 42 runs. An advisor helps only when it is stronger than the model that calls it. An earlier check found that it corrected the plan in 11 of 11 checked planning cases. Watch the first implementme runs without it.

## Prompt cache: how it works here

- The cache is shared by all sessions of the account, but only for a prompt prefix that is byte-identical. The order is tools, then system prompt, then messages. The first different byte ends the shared part.
- Price on Claude Opus 5.5, per million tokens: cache write $5 (5-minute lifetime) or $8 (1-hour lifetime), cache read $0.20, input $4, output $20.
- The tool definitions and the start of the system prompt are already shared between sessions. Measurement: a second test session read 14,748 tokens that an earlier session had written.

## The 5-minute cache for headless sessions

Claude Code writes the cache of a headless session with the 1-hour lifetime. `provider_claude.py` sets `FORCE_PROMPT_CACHING_5M=1` for each headless session (`HEADLESS_ENV`): the planner, the implementer, the reviewer and the Learn writer.

- Why: an implementme session makes its model calls seconds apart, so a 5-minute cache does not expire. A 5-minute write costs 1.25x input, a 1-hour write 2x.
- Measurement: info-collector T-19 implementme (2026-12-08) cost $1.47. Cache writes were about 50% of that cost (74k tokens at the 1-hour lifetime), output about 35%, cache reads about 10%. The expected saving is about $0.22 per session, about 15-20%.
- The agents of a build have it since 2026-12-24. Before, we feared that one long command ends the cache. Measurement on past sessions: 2 of 164 implementer sessions and 6 of 182 reviewer sessions had a pause of more than 5 minutes. The expected saving is 21% to 26% of their cost (calculated, not measured). Compare the cost of the next 10 items.

> Warning: `FORCE_PROMPT_CACHING_5M` is not in the Claude Code docs. It was found in the Claude Code 2.1.339 binary. A test on 2026-12-08 showed that it works in `claude -p`. A Claude Code update can change or remove it without notice.

How to check that it still works: open `.git/shipit/T-<n>/wave-implementme.json` in the app repo. `usage.cache_creation.ephemeral_5m_input_tokens` must be above 0 and `ephemeral_1h_input_tokens` must be 0. If not, the setting stopped working: remove it from `contracts.py`, or find the new setting.

Related settings in the same binary, not tested: `CLAUDE_CODE_PROMPT_CACHE_TTL`, `CLAUDE_CODE_SUBAGENT_PROMPT_CACHE_TTL`, `ENABLE_PROMPT_CACHING_1H`.

## Quick sessions (`skills/quick/quick.py`, 2026-12-11)

Since quick 2.0.0 these sessions start from `rules/contracts.json`, as each other agent. The table shows the first form and its reasons.

Each headless session of `/irs:quick` starts lean. Sources: Claude Code docs (cli-reference, headless, prompt-caching, env-vars, costs) and Anthropic's posts on context engineering and long-running agents. All flags exist in Claude Code 2.1.345.

| Setting | What it does | Why |
|---|---|---|
| `--strict-mcp-config --mcp-config '{"mcpServers":{}}'` | Loads no MCP server. | A build needs no browser or docs tools. |
| `--disable-slash-commands` | Loads no skills or commands. | The rules come in the system prompt. |
| `--tools "Read,Edit,Write,Bash,Grep,Glob"` | Only these built-in tools. | Fewer tool definitions in every call. On macOS the default set has no Grep or Glob. |
| `--append-system-prompt-file rules-build.md` / `rules-check.md` / `page.md` | The rules go in the system prompt. quick.py writes the two `rules-` files to the run dir: shipit's `implementer.md` + `build.md`, or shipit's `reviewer.md` + `check.md`. | No first Read call, the rules stay in the cache prefix, and they survive auto-compaction. |
| `--max-budget-usd` (build 10, fix 5, check 5, page 5) | Stops a session at the cap. | A runaway session cannot cost much. The cap is an estimate, so it can go over a little. |
| `FORCE_PROMPT_CACHING_5M=1` | 5-minute cache writes. | No subagents, so calls are seconds apart. It is in the env-vars docs now. |
| `CLAUDE_CODE_DISABLE_AUTO_MEMORY=1` | No auto memory. | The session needs only the spec and the repo. |
| `BASH_MAX_TIMEOUT_MS=240000` | A command of more than 4 minutes goes on in the background, and the agent gets a call. Claude Code stops no command for it. | The cache lives 5 minutes. Each call starts that time again. |
| `BASH_MAX_OUTPUT_LENGTH=10000` | Shorter Bash output (default 30000 characters). | Long test logs fill the context. |
| Fresh session per step, spec + git commits as the handoff | Build, check and fix never share a conversation. | Context rot: recall drops as context grows. The check is independent of the build. |

Not used:
- `--bare`: it skips CLAUDE.md, hooks, skills and MCP, but it needs an API key. It ignores the claude.ai login, so it moves cost from the plan to per-token billing.
- `--effort medium`: not needed. Each session already runs at `medium` (see "Effort" under Models).
- `--max-turns`: in the docs, but not in `claude --help` of 2.1.345. The budget cap does the same job.
- Build (Sonnet) and check (Opus) cannot share a cache, because the cache depends on the model.

Measure: each session's `usd`, `calls` and `minutes` are in the quick.py output. The JSON log of each session is in `.git/quick/<slug>/run-<n>/`. Compare `usage.cache_creation` and `usage.input_tokens` between runs.

## The contracts of the agents (`rules/contracts.json`, 2026-12-24)

- Each agent has its rules in the system prompt (`--system-prompt-file`). It replaces the default prompt of Claude Code, because most of that text is for a talk with a person. The planner, retro and the quick sessions keep the default prompt and add their rules (`append` in the contract).
- The first message has the task file, AGENTS.md and the facts that a script can find. Before, an agent used its first calls to read them.
- The implementer has only Read and Bash. Past implementers wrote files with Bash: Edit and Write had 0 uses in 58 runs.
- grill and architecture have no web tools and no research rules. The research agent is a session of its own (`skills/research/ask.py`), so the talk reads only its short answer. Why not a subagent: a subagent gets only the tools that its parent has, so the talk had to keep the web tools.
- Each headless session has a cost limit and a time limit. A session that reaches its cost limit ends with an error and no result (test, 2026-12-24).
- Test with small sessions (2026-12-24): the tools and the files of a session are those of its contract, and a second session reads the rules from the cache.
- Not tested with real items: the new texts.

## Context per role (`skills/shipit/roles.py`, 2026-12-18)

The table is from before the contracts. Look at the contracts for the tools of today.


Each role loads only what its job needs. `roles.py` holds the tools, the MCP servers and the instruction files of each session role. The table is a measurement from before shipit 2.0.0: the two shipit sessions in it do not exist any more. Not measured: the agents as headless sessions.

Tokens at session start, in the content-studio repo (`/context`; for a subagent, the prompt of its first model call):

| Role | Before | After | Tools | Instruction files |
|---|---|---|---|---|
| wave implementme | 22.0k | 6.9k | Read, Edit, Write, Bash | project only |
| wave shipit | 21.9k | 9.9k | the same + Agent, SendMessage | none |
| implementer | 10.4k | 6.7k | Read, Edit, Write, Bash | none |
| reviewer | 10.1k | 6.1k | Read, Bash | none at start; it reads the project files itself |
| grill, architecture (launcher) | 22.0k | 13.2k | Read, Edit, Write, Bash, WebSearch, WebFetch, AskUserQuestion, Agent | all |
| research (launcher) | 22.0k | 11.2k | the same, no Agent | all |
| ready, implementme, retro (launcher) | 22.0k | 9.9k | Read, Edit, Write, Bash, AskUserQuestion | all |
| shipit (launcher) | 22.0k | 14.4k | Read, Edit, Write, Bash, Agent, SendMessage | all |

- No role loads MCP servers or the skill list. The skill list goes away because the Skill tool is not in `--tools`. A `/irs:` command still works.
- The tool lists come from past runs. 58 implementer runs and 56 reviewer runs used only Bash and Read. 22 planning and 22 build sessions of waves used only Bash, Read, Write, Edit, Agent and ScheduleWakeup (4 calls). Edit and Write stay for the implementer, so that another model can use them.
- A subagent gets only the tools that its parent session also has (test, 2026-12-18). A parent with no Edit gives a subagent with no Edit, and no error. Since shipit 2.0.0 the agents are sessions of their own, so this does not apply to them.
- `Agent(<type>)` in `--tools` removed the Agent tool in a test. Use `Agent`.
- `--setting-sources project,local` did not remove `~/.claude/CLAUDE.md` in a test, and it turned on the skills that the user settings turn off. `claudeMdExcludes` works.
- A skill cannot remove context that is already loaded. For a typed skill, the launcher starts a new session with the role's options: `python3 skills/shipit/roles.py grill chunk 3`. `hooks/role_session.py` blocks the skill in a session without its role.
- Rules are plain Markdown in each role's file, so they apply to any model. What loads at start is a setting of the tool that starts the agent. `omitClaudeMd`, `--tools` and `claudeMdExcludes` are for Claude Code only.
- Where the rules went: implementme copies the project rules that apply into IMPLEMENTME.md. The reviewer reads the project files itself, so it can find a rule that implementme missed.
- Quick sessions still load the CLAUDE.md files, and they also get the role files.

## The owner's Chrome in the chats of shipit home (2026-12-30)

`home-lead`, `home-chat` and `home-work` have `"chrome": true` in their contract. `provider_claude.py` gives them `--chrome` and `ToolSearch`. Each other mode keeps `--no-chrome`.

Measured context of a first turn with Claude Code 2.1.358:

| Start command | Tokens |
|---|---|
| `--no-chrome` | 6,600 |
| `--chrome` | 18,500 |
| `--chrome` and `ToolSearch` | 9,600 |

So `ToolSearch` is necessary: the browser tools then load only when a chat needs them.

## Ideas not built

### Share the first file reads between the sessions of a wave

The sessions of a wave read the same files first (plan.md, the implementme skill files, AGENTS.md, folder READMEs). Today each session writes them to the cache again, because each session's prefix is different before these reads:
- the system prompt names the working folder, and each item has its own worktree;
- the first message names the item (`/irs:implementme T-19 wave`).

How it could work: one base session reads the shared files. Each item continues from a copy of it with `claude -p --resume <base session> --fork-session "<item prompt>"`. All copies must run in the same folder, so that the system prompt stays identical. They would then work on their worktree through full paths.

Estimate (2026-12-08): about 18k shared tokens per item, so about $0.14 saved per item (about 10% of an implementme session), minus the base session.

Not built because the saving is small and the full-path work is more likely to go wrong. Look at it again when waves often have 5 or more items, or when plan.md grows a lot.

## Smaller fixes (done 2026-12-08)

- The wave summary gives each headless session's cost (`total_cost_usd`), number of model calls, minutes and cache lifetime (since shipit 2.0.0: only the total cost). The chunk report has a column for it.
- implementme reads plan.md and its template with the Read tool. Before, a `cat` of plan.md with other files gave 42KB of output. Claude Code saved it to a file, and the session needed an extra call to read it.
- implementme gets its own version in its first Bash call. Before, it used 2 extra calls to read its SKILL.md.
- learn.md tests the flag with `[ -e ]`, not `ls`. `ls` on a missing file exits 1, and Claude Code shows that as an error.
- An item that needs the owner keeps its draft IMPLEMENTME.md in its worktree. `/irs:implementme T-n` in that worktree asks the questions and updates the draft, so the answer does not cost a second planning run (about $1.50).
