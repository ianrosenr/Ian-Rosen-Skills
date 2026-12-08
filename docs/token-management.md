# Token management

This file records how the skills keep token cost low, the measurements behind each decision, and ideas that we did not build yet. Read it before you change a model, a cache setting or the way shipit starts sessions.

## Models

Each skill sets its own model in its frontmatter (`model:`), so no step depends on the user's default model. A test showed that frontmatter `model:` also applies in a headless `claude -p` session (2026-12-08).

| Step | Model | Why |
|---|---|---|
| `/irs:grill`, `/irs:architecture` | Opus | They write the plan and the decisions. A wrong `after:` mark can break `main`. |
| `/irs:ready` | Opus | The user's yes here approves the chunk for wave mode. |
| `/irs:implementme` (typed and headless) | Opus | Its gap check is the only check before the build in wave mode. |
| `/irs:retro` | Opus | It finds why a skill failed and edits the skills. |
| `/irs:research` and the research subagent of grill and architecture | Sonnet | Many web reads. The user checks the findings in architecture. |
| `/irs:shipit` (build, comment and wave mode, and the headless shipit session) | Sonnet | It coordinates: commands, subagents, PR, report. |
| Implementer subagent (`agents/implementer.md`) | Sonnet | It follows an exact IMPLEMENTME.md. |
| Reviewer subagent (`agents/reviewer.md`) | Opus | It is the safety net. |

The owner chose these on 2026-12-08. One frontmatter value covers each skill in all its modes: implementme covers the typed and the headless session; shipit covers build, comment and wave mode and the headless shipit session.

## Prompt cache: how it works here

- The cache is shared by all sessions of the account, but only for a prompt prefix that is byte-identical. The order is tools, then system prompt, then messages. The first different byte ends the shared part.
- Price on Claude Opus 5.5, per million tokens: cache write $5 (5-minute lifetime) or $8 (1-hour lifetime), cache read $0.20, input $4, output $20.
- The tool definitions and the start of the system prompt are already shared between sessions. Measurement: a second test session read 14,748 tokens that an earlier session had written.

## The 5-minute cache for headless implementme

Claude Code writes the cache of a headless session with the 1-hour lifetime. `wave.py` sets `FORCE_PROMPT_CACHING_5M=1` for each headless implementme session (`IMPLEMENTME_ENV` in `skills/shipit/wave.py`).

- Why: an implementme session makes its model calls seconds apart, so a 5-minute cache does not expire. A 5-minute write costs 1.25x input, a 1-hour write 2x.
- Measurement: info-collector T-19 implementme (2026-12-08) cost $1.47. Cache writes were about 50% of that cost (74k tokens at the 1-hour lifetime), output about 35%, cache reads about 10%. The expected saving is about $0.22 per session, about 15-20%.
- Not for the headless shipit session: it waits for its implementer subagent, sometimes for more than 5 minutes (T-42: 15 minutes). The cache would expire during the wait and be written again.

> Warning: `FORCE_PROMPT_CACHING_5M` is not in the Claude Code docs. It was found in the Claude Code 2.1.339 binary. A test on 2026-12-08 showed that it works in `claude -p`. A Claude Code update can change or remove it without notice.

How to check that it still works: open `.git/shipit/T-<n>/wave-implementme.json` in the app repo. `usage.cache_creation.ephemeral_5m_input_tokens` must be above 0 and `ephemeral_1h_input_tokens` must be 0. If not, the setting stopped working: remove it from `wave.py`, or find the new setting.

Related settings in the same binary, not tested: `CLAUDE_CODE_PROMPT_CACHE_TTL`, `CLAUDE_CODE_SUBAGENT_PROMPT_CACHE_TTL`, `ENABLE_PROMPT_CACHING_1H`.

## Ideas not built

### Share the first file reads between the sessions of a wave

The sessions of a wave read the same files first (plan.md, the implementme skill files, AGENTS.md, folder READMEs). Today each session writes them to the cache again, because each session's prefix is different before these reads:
- the system prompt names the working folder, and each item has its own worktree;
- the first message names the item (`/irs:implementme T-19 wave`).

How it could work: one base session reads the shared files. Each item continues from a copy of it with `claude -p --resume <base session> --fork-session "<item prompt>"`. All copies must run in the same folder, so that the system prompt stays identical. They would then work on their worktree through full paths.

Estimate (2026-12-08): about 18k shared tokens per item, so about $0.14 saved per item (about 10% of an implementme session), minus the base session.

Not built because the saving is small and the full-path work is more likely to go wrong. Look at it again when waves often have 5 or more items, or when plan.md grows a lot.

## Smaller fixes (done 2026-12-08)

- The wave summary gives each headless session's cost (`total_cost_usd`), number of model calls, minutes and cache lifetime (`sessions` in the wave.py output). The chunk report has a column for it.
- implementme reads plan.md and its template with the Read tool. Before, a `cat` of plan.md with other files gave 42KB of output. Claude Code saved it to a file, and the session needed an extra call to read it.
- implementme gets its own version in its first Bash call. Before, it used 2 extra calls to read its SKILL.md.
- learn.md tests the flag with `[ -e ]`, not `ls`. `ls` on a missing file exits 1, and Claude Code shows that as an error.
- An item that needs the owner keeps its draft IMPLEMENTME.md in its worktree. `/irs:implementme T-n` in that worktree asks the questions and updates the draft, so the answer does not cost a second planning run (about $1.50).
