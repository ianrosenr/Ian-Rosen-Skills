# Ian-Rosen-Skills

Claude Code skills for building an app one small, reviewed PR at a time. You make the decisions in short conversations, agents write the code, and you review each PR that is critical or not fully proven before it merges.

## Install
Claude Code plugin `irs`; commands are `/irs:grill`, `/irs:shipit`, ...
```
claude plugin marketplace add ianrosenr/Ian-Rosen-Skills
claude plugin install irs@irskills
```
Every repo made by `/new-repo` already declares it in `.claude/settings.json`, so opening one in Claude Code offers to install it. The launcher and each wave update the skills by themselves. By hand: `claude plugin marketplace update irskills && claude plugin update irs@irskills`.

Working on the skills themselves: `claude --plugin-dir ~/Projects/Skills` loads your local copy (edits apply on the next session) instead of the installed one.

Needs: `gh` (logged in), `git`. Apps default to Python (uv, pytest, pytest-xdist with `-n 4`).

shipit chooses the provider of each session by itself (Claude Code or Codex), from the usage of each plan. Each agent and each typed skill works on each provider. `shipit provider codex` names one provider. The rule of the choice, the limits of each provider, and how to add one: [docs/providers.md](docs/providers.md).

## The flow
Two files drive everything in the app repo:
- `plan.md`: vision, research, decisions, and chunks of line items. One line item = one PR = one feature, end to end.
- `IMPLEMENTME.md`: exact instructions for the one line item being built. It becomes the GitHub issue, and the PR deletes it.

| You type | What happens |
|---|---|
| `/new-repo <name>` | Creates the repo (separate tool). |
| `/irs:grill [chunk N \| <feature>]` | The "what". First session (no plan.md): you brain-dump, then questions until plan.md's headers are answered (vision, users, hosting, growth, non-goals, UI preferences); your dump is saved cleaned up (grammar only) in `docs/brain-dump.md`. No chunks yet. `chunk N`: brain dump about that chunk, then questions until its action items are known step by step. |
| `/irs:research [question]` | No question, after the first grill: does this exist already, what can we use instead of building, pursue verdict. With a question: the tried-and-tested ways to do it at this app's size and growth, with a recommendation and sources. Findings go in `docs/research/`. |
| `/irs:architecture [chunk N]` | The "how". First session (plan.md has no chunks): settles with you how many chunks the project takes and what each one at its core will figure out and build (header + description); the chunk's own grill and architecture sessions add the step-by-step action items. `chunk N` (after its grill): decides what it needs, one ADR per decision in `docs/adr/`, one row per decision in `docs/decisions.md`, completes the action items, ending with an architecture page item. |
| `/irs:ready` | Checks the chunk for obvious gaps. On your yes, marks it ready, opens a plan PR (plan.md + ADRs) and merges it when its checks pass. You never merge a plan PR. |
| `/irs:shipit` (no IMPLEMENTME.md) | Builds the ready items of all ready chunks: each item whose `after:` items are merged, at most 4 at the same time, in its own worktree with fresh sessions, one PR each. It reports when each PR waits for you; after your merge, the next `/irs:shipit` starts the next items. A merge by shipit starts them in the same run. Your `/irs:ready` yes approves the items. `approve-plans on` makes you approve each IMPLEMENTME.md first. The reviewer agent runs in all cases. |
| `/irs:implementme` | Writes IMPLEMENTME.md for one line item, in this session. You review it and ask for edits. Use it to answer a wave item's questions. |
| `/irs:shipit` (with IMPLEMENTME.md) | Your approval. Creates the issue, then implement, review, at most two fixes, each with a review, then stops and reports. Clean -> PR (checks off the line item, deletes IMPLEMENTME.md). |
| `irs home` (in a terminal, one time) | Then `http://127.0.0.1:4747` is always ready: one window with a lead agent that you can always talk to, and a separate chat for each item that waits for you ([docs/home.md](docs/home.md)). |
| `/irs:shipit <PR#>` | After you comment on the PR: the implementer addresses each comment, the reviewer checks the fixes, replies go on each thread. You resolve threads and merge. |
| `/irs:quick [what the tool does]` | Slim flow for small tools ([below](#quick-flow-for-small-tools)). One conversation: architecture and logistics questions only, plus a fixed security and cost check. Then fresh sessions build, test end to end and check the whole tool, and open one PR. It merges by itself when the check is clean, the architecture page is complete and no security or cost item applies. |
| `/irs:ui [page, file or fault]` | Finds and fixes weird interactions, spacing and formatting faults of a web page, on phone and desktop. It loads only when you type it. |
| `/irs:browser [task]` | Does a task in Google Chrome, headless. It opens a window only when you ask for one, for example to log in. It opens only the sites of the task. The agent also loads it when you ask for a browser task. In another program: `irs browser`. |
| `/irs:retro` | Optional: a daily review job reads each shipit report and opens a PR here. Use this when you want to look at one miss yourself: we find which step let the problem through, fix that skill here, add test cases with your expected output (not run), open a PR in this repo. Then `/irs:shipit` re-runs the same item. |

The `/irs:shipit` run reports when each PR waits for you. After your merge, the next `/irs:shipit` starts the next items. When a chunk is done, the next chunk gets `/irs:grill chunk N`, then `/irs:architecture chunk N`, then `/irs:ready chunk N`. Every grill and architecture session opens with your brain dump and offers research. Each command ends by naming the next one, and every step works from a fresh session because state lives in files and GitHub.

## Planning: from idea to a ready chunk
Before any code, two conversations build `plan.md`. Nothing is committed until you approve a chunk.

```
/new-repo my-app                 empty repo: rules, checks, protection, plugin
  │
/irs:grill                       first session: you brain-dump everything first (no questions until you're done)
  │   then a light, non-technical conversation about only what the dump left out, one question at a time:
  │   vision, users, hosting, growth (now, next year, maximum potential, how fast), non-goals, UI preferences
  └─► plan.md (every header but Chunks), docs/brain-dump.md (your words, grammar fixed)
  │
/irs:research                    optional idea check: competitors, services to use instead of building, pursue verdict
  └─► docs/research/<date>-<slug>.md
  │
/irs:architecture                first session: you brain-dump the tech you want / don't want; research offered;
  │   the versions (version 1 = the smallest app on its real infrastructure), then every chunk to completion,
  │   agreed with you (one capability each, 2-10 items, each in a version)
  │   and how many repos; records a decision only when you say it is decided ("decided, or discuss?")
  └─► plan.md ## Chunks: per chunk a header, a description of what it will figure out and build, and two session items
  │
per chunk:
/irs:grill chunk N               brain dump about the chunk, research offered, questions until each step is clear
  └─► the chunk's action items (one PR each), only from what you said; Grill session ticked
/irs:architecture chunk N        brain dump about the build, research offered; layout, data, interfaces, dependencies,
  │   security, tests; simplest option first; security and data-loss questions always asked
  └─► docs/decisions.md (one row per decision), docs/adr/NNNN-*.md per decision, docs/hosting.md, AGENTS.md ## Layout,
      action items refined to one feature each, Architecture page line (rework | skip);
      rework -> last item = architecture page + diagram; session ticked
  │
/irs:ready                       checks the chunk for obvious gaps (open questions, security,
  │                              data loss, items that split one feature or are too big, missing ADRs)
  │   gaps → answer them (in chat or another /irs:architecture), re-run /irs:ready
  └─► your yes → status: ready = chunk approved; ready merges the plan PR (plan.md + ADRs)
```
- **Grill is the "what", architecture is the "how".** If you start talking technology in grill, it's parked for architecture; if an architecture answer would change what the app does, it sends you back to grill.
- **You do not wait for a build.** While `/irs:shipit` builds, answer the questions of the next chunk in a second terminal. shipit lists them. An answer that needs unfinished work gets a mark, and shipit checks it against the real code before it builds ([docs/shipit.md](docs/shipit.md#answer-questions-while-shipit-builds)).
- **You approve in chunks.** Only the next chunk gets action items; later chunks stay as descriptions and questions until their turn: `/irs:grill chunk N`, `/irs:architecture chunk N`, then `/irs:ready chunk N`.
- **Only your words.** plan.md holds only what you said or picked. Claude may offer options with a recommendation; anything it doesn't know, it asks. Exception: small gaps. Two settings, `edge-cases` and `flow`, say how small ([question tiers](docs/shipit.md#question-tiers-edge-cases-and-flow)). Name what you care about in your brain dump. Claude picks the rest and marks each one `(UI pick)`, `(edge pick)` or `(flow pick)`, so you see it in the plan PR. Security, money, data loss and choices that are expensive to reverse are always your decision.
- **Sessions are resumable.** Everything is written to plan.md as you go, so `/clear` between steps is fine. It also costs less: run `/clear` before each `/irs:implementme`, because every model call reads the whole conversation again. `/irs:shipit` is a script for a terminal: typed in Claude Code, a plugin hook shows its command.

## Inside `/irs:shipit`
Full guide: [docs/shipit.md](docs/shipit.md) (setup, waves, each result and what to do, merging, settings, problems and fixes). Models, cache settings and cost ideas: [docs/token-management.md](docs/token-management.md).

shipit is a script, so each step is the same in each run. It starts a Claude session only to write IMPLEMENTME.md, to write code, to review code and to write the `## Learn` section. Start it in a terminal: `shipit` ([make this short command one time](docs/shipit.md#start-it-in-a-terminal)). Ctrl+C stops it, and the next start continues.

One line item, one run, one PR. You stay in control at three points: approving IMPLEMENTME.md (your `/irs:ready` yes, or each file with `approve-plans on`), reading the report, and merging the PR (shipit merges a small, proven PR that is not critical by itself).

Waves: architecture gives each item an `after:` mark, for example `(after: T-10)`. No mark = after the item above it. `/irs:shipit` with no IMPLEMENTME.md runs `wave.py`:
1. It finds the wave: each unchecked item of a ready chunk whose `after:` items are checked on main.
2. Each item gets a git worktree (a second working folder on its own branch) in `<repo>-worktrees/T-<n>`.
3. In each worktree, a fresh headless session writes IMPLEMENTME.md (`/irs:implementme T-n wave`). An item with Questions stops and waits for you.
4. Two items that touch the same file: the later one waits until the PR of the other one is merged.
5. `build.py` runs the build below. At most 4 items run or wait for your merge at the same time.
6. While a PR waits for you, it plans the item that needs it. It merges small, proven changes that are not critical by itself (`auto-merge off` stops that), and then starts the next items. It ends when each PR waits for you, and gives one line per item: merged, PR, needs you or not clean. After your merge, the next `/irs:shipit` updates the other PRs and starts the next items. One wave runs for one repo at a time.

Waves page: `/irs:architecture` and `/irs:ready` draw the planned waves in `docs/waves.html` (`skills/shipit/waves_html.py`): one column per wave, one row per chunk, warnings, and notes in plain words. Open it to check the plan by eye before you confirm it.

Example: T-11, T-12 and T-13 need T-10. `/irs:shipit` builds T-10. You merge it and run `/irs:shipit` again. The other three then start at the same time. Parallel PRs can pass CI alone and break main together, so the repo must require tests and an up-to-date branch before a merge.

Build of one item:

```
/irs:shipit
  1. issue      gh issue create, body = IMPLEMENTME.md (re-run: reuse the issue, keep the old commits in old/*, reset the branch)
  2. implement  implementer (its own session): tests first, only the files IMPLEMENTME.md lists
  3. review 1   reviewer (its own session): whole diff, defects only, each with evidence
                at the same time: security agent (its own session), only reads; its findings join review 1
       clean ───────────────────────────────────────────────┐
       findings → 4. fix (implementer) → 5. review 2         │
                    (only text changed → no review 2)       │
                    clean ──────────────────────────────────┤
                    findings → one more fix and review 3    │
                    still findings / question → STOP        │
                      report: what's done, what's open;     │
                      no PR                                 │
                      next: the daily report review         │
  6. PR  ← ─────────────────────────────────────────────────┘
     removes IMPLEMENTME.md, checks the line item off in plan.md,
     body: summary, one real run, "Before you merge", "Closes #<issue>"
  you review on GitHub, then merge: issue closes, branch is deleted
```
- False text is a finding in review 1. Later it is a finding only when a reader who follows it can do damage. The reviewer does not report style in text.
- Never a fourth review round: if three rounds don't settle it, the process has a gap. The branch stays for you, and the daily report review opens a PR here (`/irs:retro` is optional).
- Implementer or reviewer hits a decision IMPLEMENTME.md doesn't make: it stops and asks (an andon) instead of guessing.
- Your PR comments: `/irs:shipit <PR#>` runs the same loop on them (fix, review, at most 3 rounds), replies on each thread and pushes. Questions get answers, not code. You resolve threads.
- Every run's details are saved in `.git/shipit/T-<n>/` (never committed) for `/irs:retro`.

## Quick flow for small tools
Use `/irs:quick` for a tool where you do not care how the code looks inside. Use the full flow for important work.

```
/irs:quick                       in a repo made by `nr new`
  1. brain dump                  what goes in, what comes out, who uses it, where it runs
  2. questions                   architecture and logistics only, one at a time, with a recommendation
                                 (runtime, how it starts, where it runs, input, output, storage, services, end-to-end check)
                                 Claude picks code structure, names and libraries itself
  3. stop list                   secrets, auth, exposed port or URL, personal data, deleting data,
                                 paid service, paid dependency; each one that applies -> asked and approved; automerge: yes unless you ask to read the PR
  4. spec                        docs/quick/<slug>.md; you say "build it"
  5. quick.py (background)       branch quick-<slug>, then fresh headless sessions:
                                 build (sonnet)
                                 check (opus: bugs, security, stop list)
                                 findings -> fix -> check round 2 (never a third)
                                 page (sonnet: architecture page + diagram of the final code, no video)
  6. one PR                      merges by itself when: automerge: yes, check clean, no stop list item beyond the approved list, CI passes or no CI,
                                 architecture page complete
                                 else it waits for you, with the reason
```
- A build session never asks you anything. A gap in the spec: it picks the simplest option and writes it in the spec's Decisions as "(Claude)". A stop list item the spec does not approve: it stops. Run `/irs:quick` again to answer, and the build continues on the same branch.
- Tests never call a paid or real outside service.
- quick has its own complete rules. Rules that shipit and quick share are one file in `rules/parts/`.
- Files: `rules/complete/quick-*.md` (the talk and each session), `skills/quick/spec-template.md`, `skills/quick/quick.py` (the steps between the sessions). Run files: `.git/quick/<slug>/run-<n>/` (never committed).
- Each session starts lean (no MCP servers, no skills, rules in the system prompt, a budget cap). See `docs/token-management.md`, "Quick sessions".
- The page session writes `docs/architecture/` once, at the end, with the full flow's page kit (`skills/architecture/page/`). The Decisions section lists the spec's Decisions. It may change only `docs/architecture/`, `docs/README.md` and `AGENTS.md`; a change elsewhere blocks the merge. A page that fails or is incomplete also blocks the merge. Needs `brew install d2`.
- No plan.md, chunks, ADRs, IMPLEMENTME.md or issue. No report for `~/Projects/shipit-reports/`.

## What to use when
| Situation | Use |
|---|---|
| Small tool, you do not care about the code inside | `nr new` in your terminal, then `/irs:quick` in the new repo |
| New app idea, no repo yet | `/new-repo <name>`, then `/irs:grill` in it |
| Repo exists but has no plan.md | `/irs:grill` |
| Idea talked through, not sure it's worth building | `/irs:research` |
| "How do apps like mine usually do X?" | `/irs:research <question>`, or ask it in a grill or architecture session: that session asks the research agent |
| A chunk's line items need technical decisions | `/irs:architecture chunk N` |
| One line item is big (new component, data or outside service) | `/irs:architecture T-n` |
| Chunk looks done in plan.md, want to start building | `/irs:ready chunk N` |
| Chunk ready (plan PR merged), or a wave's PRs merged | `/irs:shipit` |
| A wave item needs you | In its `<repo>-worktrees/T-n` folder, `/irs:implementme T-n` asks you its questions. Then run `/irs:shipit` in the main folder. A run that still goes builds it by itself |
| You want to merge each PR yourself | `/irs:shipit auto-merge off` (on again: `auto-merge on`). See [Automatic merges](docs/shipit.md#automatic-merges) |
| You want to read each IMPLEMENTME.md first | `/irs:shipit approve-plans on` (off again: `approve-plans off`) |
| The planning sessions ask too many or too few questions | `/irs:shipit edge-cases all\|key\|core` and `/irs:shipit flow all\|key\|core` (default: `key`). See [question tiers](docs/shipit.md#question-tiers-edge-cases-and-flow) |
| IMPLEMENTME.md looks wrong | Say what to change in the same session; it rewrites the file |
| IMPLEMENTME.md looks right | `/irs:shipit` (a hook shows the command for a terminal) |
| You want to learn the tech while you decide and review | `learn on` on any of grill, architecture, implementme or shipit. It stays on in this clone until `learn off`. |
| You left review comments on a PR | `/irs:shipit <PR#>` |
| Report says "not clean", or a PR comment shows the reviewer should have caught something | Nothing: the daily report review reads the report. To finish the item, ask your coding agent in its worktree. Optional: `/irs:retro` |
| After a `/irs:retro` PR merged | `/irs:shipit` (re-runs the same item) or `/irs:implementme T-n` first if IMPLEMENTME.md was the gap. A wave item: run them in its `<repo>-worktrees/T-n` folder |
| Chunk finished, next chunk's Grill session unticked | `/irs:grill chunk N` |
| New feature idea | `/irs:grill <feature>` (becomes a new chunk, in the version where it fits) |
| Not sure where you are | Run `/irs:implementme`: it checks for open PRs, ready chunks and what the next chunk needs, then tells you |

Chunk = one capability you can see or check when it is done (a component, an integration or one decision), 2-10 feature-sized action items, so you can review its plan commit in one sitting. A one-item chunk is merged into a related chunk of the same version. Walking skeleton = production-quality code with bare-bones scope: the smallest end-to-end version that shows how the app looks and feels. Cut scope, never quality.

Version = a state of the app that you can use from start to end on its real infrastructure. Version 1 is the server, the deploy, the network and the login, with the smallest app on it. The next versions add the core purpose, most important first. Backup, restore tests and monitoring come after that, unless you want them earlier. Access security is never late. Each chunk header names its version. Full rule: `skills/grill/plan-rules.md`, `Versions`.

Architecture page: `docs/architecture/` holds a page (`index.html`, open it in a browser) and a D2 diagram, written for a junior software engineer: every acronym spelled out, one analogy family, and for each step how the hop works (transport, auth, payload, sync/async, failure, why). Question cards at the end teach ideas that the reader can use in other systems: read the question, then flip the card for the answer. No video. Each chunk in plan.md says `Architecture page: rework` or `skip: <why>`. Only a larger change gets a rework: a component added or removed, a hop added or changed, or a new trust boundary. A PR that makes such a change also updates an existing page. Claude decides if a commit needs it; most commits do not. The reviewer reports only a page statement that the change makes false. No CI job checks it. A rework chunk's last line item then checks the whole page. `/irs:quick` writes the page once, when the tool build ends. Rules: `rules/files/page-instructions.md` (a full pass) and `page-update.md` (a small update). Rebuild the diagram: `docs/architecture/build.sh` (needs `brew install d2`).

Learn mode: a sticky switch that teaches you the tech while you decide and review.
- Flag: `learn on` creates `.git/irs-learn` (never committed). `learn off` deletes it. Every grill, architecture and implementme reply starts with `learn mode: on|off`.
- Where: grill and architecture add short notes to each question that uses a tech or term you may not know. IMPLEMENTME.md (and so the issue) and the PR body get a `## Learn` section, except in wave mode with approve-plans off (learning matters most in grill and architecture, where you decide).
- Notes: max 5, one per library, tool or tech pattern the change uses. Each note gives: what it is, its use here (`file:line` in the PR), how it works, why it was chosen, and what to watch in review.
- Not explained: code syntax, basics, and FastAPI (you know it).
- Rules: `skills/implementme/learn.md`.

Which file holds which fact: [docs/project-files.md](docs/project-files.md). `skills/shipit/truth.py` checks that these files agree.

UI rules: shipit gives them to the implementer when a planned or changed file is a page file, and the reviewer then tests in a browser. Page files: `.html`, `.css`, `.tsx`, `.jsx`, `.vue`, `.svelte`, and each file in a folder `web`. A repo that draws its page in other files names them in its `AGENTS.md`, for example:
```
## UI files
- `app.js`
- `ui/*`
```
A repo with a page and no such list: each `.js`, `.mjs` and `.ts` file counts. `- none` turns that off.

Folder docs: `AGENTS.md` `## Layout` lists each top-level folder; each folder has a README.md (purpose, public interface, conventions). IMPLEMENTME.md points the implementer at only the folders it needs.

Start each typed skill with the launcher `skills/shipit/roles.py` ([how](docs/shipit.md#cost)).

## Skills
| Skill | File |
|---|---|
| grill | `skills/grill/SKILL.md`, plan.md template `skills/grill/plan-template.md` |
| research | `skills/research/SKILL.md` (you ask), `ask.py` (grill and architecture ask the research agent) |
| architecture | `skills/architecture/SKILL.md`, ADR template `adr-template.md`, page templates `page/templates/` |
| ready | `skills/ready/SKILL.md` |
| implementme | `rules/complete/planner-*.md`; before the session `skills/shipit/plan_hand.py`, `plan_input.py`; check of the plan `plan_check.py`; learn mode, question tiers, form of a question: `learn.md`, `tiers.md`, `asking.md` in `skills/implementme/` |
| shipit | launcher `skills/shipit/ship.py`; wave `wave.py`; build and PR comments `build.py` with `rounds.py`; the build of a work chat of shipit home `work.py`, `work_md.py`, `work_body.py`, `review_path.py` (which changes need no review), `builder_proof.py`; PR text `pr_body.py`, the local file of the full check `stored_check.py`; reports `run_report.py`, `chunk_report.py`; merges `automerge.py`, `plan_pr.py`; holds on a PR `holds.py`; conflicts `conflict_pr.py`, the clear ones with no agent `simple_conflicts.py`; failed checks of a PR `checks_pr.py`; what both corrections share `correction.py`; facts for the agents `repo_checks.py`, `review_input.py`; start of an agent `agents.py`, `sessions.py`, `contracts.py`; launcher of the talks `roles.py`; hooks (set in `hooks/hooks.json`): `role_session.py` blocks a typed skill in a session that the launcher did not start for it, `agent_guard.py` holds the limits of the agents |
| retro | `rules/complete/retro.md` |
| quick | `rules/complete/quick-*.md`, spec template `skills/quick/spec-template.md`, runner `skills/quick/quick.py` |

## Agents: rules, tools and limits
`rules/contracts.json` has one contract for each kind of session: its level (`rules/providers.json` has the model of each level for each provider), its tools and why it needs each one, its cost and time limits, what it gets and what it returns. The adapter of the chosen provider (`skills/shipit/provider_<name>.py`) starts each session from it. A free test compares the start command with the contract.

`rules/modes/` has the text of each kind of session. A rule that more than one uses is one file in `rules/parts/`. `python3 rules/join.py` writes the complete texts to `rules/complete/`: never change those by hand. See [rules/README.md](rules/README.md).

Each file carries its own version. An agent has its version in `rules/contracts.json`.

## Tests
Skill tests are paused (owner). `tests/run.py` exits at start, and CI `skill-tests` runs no cases and passes. Writing new cases is still fine; nothing runs them. To run tests again, remove the `sys.exit` line in `tests/run.py` and the early `exit 0` in the workflow.

```
python3 tests/run.py            # all cases
python3 tests/run.py shipit     # one skill folder
python3 tests/run.py --case reviewer-missing-name-check --runs 3
```
Free check that every skill's frontmatter parses: `uv run --with-requirements tests/requirements.txt tests/check_frontmatter.py`.

Each run builds a fresh temp workspace from the case's fixture, runs the skill in a fresh `claude -p` session (never resumed, never saved), and a judge model grades the output against `expected.md`. No cached inputs, no baselines. Costs tokens. Results go to `tests/results/<time>/` (gitignored).

CI (when on): `.github/workflows/skill-tests.yml` runs on PRs that are not drafts. Open a PR as a draft to commit freely: the check fails with "draft: tests not run", so a draft never counts as tested. "Ready for review" runs the tests, and each later push runs them again. It is a required check on main. It runs only the cases that the changed files need (`tests/pick_cases.py`): a changed skill file runs the cases that name it in `case.toml` (a template or page file runs its folder's `SKILL.md` cases), and a changed case runs that case. A change to `tests/run.py` runs all cases. No matching case -> the job passes. Results are a run artifact. Manual run: `gh workflow run skill-tests -f skill=<x>` (empty = all). Auth: repo secret `CLAUDE_CODE_OAUTH_TOKEN` (make it with `claude setup-token`).

A case is a folder `tests/cases/<skill folder>/<case>/`:
- `case.toml`: `skill = "../rules/complete/reviewer-round1.md"` (the file under test, relative to `skills/`); optional `offline = true` turns off the agent's web tools
- `files/search-results.md` (offline cases): fixed search results with links; the prompt tells the agent to use them as its only sources. The research cases use this, so they make no live searches.
- The cases of the implementer, the reviewer, the planner and the page are older than their new rules. Before you run one, give its prompt the input that the script gives now (`agent_input.py`).
- `prompt.md`: what the agent is told; `{skill}` becomes that file's absolute path
- `files/`: the fixture, copied into the workspace
- `setup.sh` (optional): runs in the workspace after copying (e.g. builds git history)
- `expected.md`: bullets starting `must:` or `must not:`, in your words

`/irs:retro` adds a case for every gap it fixes, so this set grows from real misses.

