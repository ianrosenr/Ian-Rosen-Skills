# Which model of each provider does the work

shipit names no model in its scripts. Each agent has a level in `rules/contracts.json`: `strong` (planning, review, the lead chat) or `standard` (building). `rules/providers.json` gives the model of each level for each provider.

This page gives the match between the providers, and the reasons. All data is from 2026-12-28. Check it again when a provider releases a new model.

## The match

| Level | Claude (in use) | OpenAI, for Codex | Gemini | How sure |
|---|---|---|---|---|
| `strong` | Opus 5.6 (`opus`) | `gpt-6.3-astra` | `gemini-4-carbon` | OpenAI: high. Gemini: medium |
| `standard` | Sonnet 5.6 (`sonnet`) | `gpt-6.2-sol` | `gemini-4-neon` | OpenAI: high. Gemini: medium |
| Information: the small model | Haiku 5.5 | `gpt-6-luna` | `gemini-helium` | medium |
| Information: the top model | Fable 5.2 | `gpt-6.3-astra` with more effort | `gemini-4-carbon` | low: OpenAI and Google have no model above these |

- The OpenAI models are in `rules/providers.json`. The installed Codex 0.166.0 has both on its list (`~/.codex/models_cache.json`).
- Gemini is not in `rules/providers.json`. Its program is not installed on this Mac, and shipit has no adapter for it. "Gemini, ready to copy" below has the entry.
- shipit uses no Haiku and no Fable. The two rows are there for a later decision.

## Measured facts

### Price and context size (from each vendor)

Prices are in USD for one million tokens.

| Model | Input | Cached input | Output | Context size |
|---|---|---|---|---|
| Claude Opus 5.6 | 4 | 0.20 | 20 | 1M |
| Claude Sonnet 5.6 | 2 | 0.10 | 10 | 1M |
| Claude Fable 5.2 | 8 | 0.20 | 40 | 1M |
| Claude Haiku 5.5 | from 0.10 | from 0.01 | from 0.50 | 1M |
| `gpt-6.3-astra` | 8 | 0.40 | 40 | 1.05M in the API, 272K in Codex |
| `gpt-6.2-astra` | 8 | 0.40 | 40 | 1.05M in the API, 272K in Codex |
| `gpt-6.2-sol` | 2 | 0.10 | 10 | 1.05M in the API, 500K in Codex |
| `gpt-6.1-terra` | 1 | 0.05 | 5 | 1.05M in the API, 500K in Codex |
| `gpt-6-luna` | 0.10 | 0.01 | 0.50 | 1.05M in the API, 272K in Codex |
| `gemini-4-carbon` | 4 | 0.20 | 20 | 1M |
| `gemini-4-neon` | 3 | 0.15 | 15 | 1M |
| `gemini-4-hydrogen` | 1.50 | 0.075 | 7.50 | not given |
| `gemini-helium` | 1.50 | 0.075 | 7.50 | 1M |

- Claude: [models overview](https://platform.claude.com/docs/en/about-claude/models/overview), read 2026-12-28. A cache read costs 5 % of the input price for Opus 5.6 and Sonnet 5.6, 2.5 % for Fable 5.2 and 10 % for Haiku 5.5.
- OpenAI: [models](https://developers.openai.com/api/docs/models) and [pricing](https://developers.openai.com/api/docs/pricing), read 2026-12-28. A request with more than 272,000 input tokens costs 2 times the input price and 1.5 times the output price. The Codex context sizes are from `~/.codex/models_cache.json` of Codex 0.166.0.
- Gemini: [models](https://ai.google.dev/gemini-api/docs/models) and [pricing](https://ai.google.dev/gemini-api/docs/pricing), read 2026-12-28. Both pages now open at `aistudio.google.com/docs`.
- These are API prices. A plan (Claude Max, ChatGPT) has a fixed price, and the tokens count against its limits.

### Agentic coding benchmarks (independent)

Vals AI ran all models with the same agent program (Mini-SWE-agent). So the numbers compare the models, not Claude Code against Codex.

| Model | Terminal-Bench 4.1 | Cost for one task | Vibe Code Bench v1.1.1 | Cost for one task | SWE-bench Multimodal |
|---|---|---|---|---|---|
| Claude Opus 5.6 | 67.17 % | $2.56 | 80.47 % | $5.53 | 61.67 % |
| `gpt-6.3-astra` | 71.72 % | $5.53 | 85.22 % | $16.01 | 43.13 % |
| `gpt-6.2-astra` | 65.66 % | $4.69 | 78.57 % | $7.92 | not listed |
| `gemini-4-carbon` | 64.14 % | $7.45 | 75.77 % | $8.25 | not listed |
| Claude Sonnet 5.6 | 62.63 % | $1.85 | 83.29 % | $4.17 | 50.00 % |
| `gpt-6.2-sol` | 58.08 % | $1.13 | 79.48 % | $3.23 | not listed |
| `gemini-4-neon` | 63.64 % | $6.42 | 80.23 % | $6.76 | not listed |
| `gemini-4-hydrogen` | 53.53 % | $7.56 | 76.16 % | $4.55 | not listed |
| `gpt-6.1-terra` | 51.01 % | $2.16 | 75.52 % | $6.00 | not listed |
| Claude Fable 5.2 | 66.16 % | $14.56 | 83.52 % | $22.13 | 62.29 % |
| Claude Haiku 5.5 | 35.86 % | $3.12 | 76.59 % | $6.07 | 43.96 % |
| `gpt-6-luna` | not listed | not listed | 65.31 % | $1.35 | 37.50 % |
| `gemini-helium` | 46.97 % | $1.27 | 74.88 % | $2.10 | not listed |

- [Terminal-Bench 4.1](https://www.vals.ai/benchmarks/terminal-bench-4-1), updated 2026-12-22: 66 long tasks in a terminal. The tasks are from the Laude Institute.
- [Vibe Code Bench v1.1.1](https://www.vals.ai/benchmarks/vibe-code-v1-1-1), updated 2026-12-22: build a web app from a text, graded by tests that click in the page.
- [SWE-bench Multimodal](https://www.vals.ai/benchmarks/swebench-multimodal), updated 2026-12-21: correct JavaScript bugs whose report has a screenshot.
- Limit: one organization ran all three. Artificial Analysis also has a [Coding Agent Index](https://artificialanalysis.ai/agents/coding-agents), but its page gave no numbers to a text reader. Opus 5.6 and Sonnet 5.6 came out on 2026-12-21, so few independent results exist.
- Limit: SWE-bench Verified is not here. Vals archived it after 2026-09-01 and says that the top models all solve it. The lists of other sites do not agree.

### Numbers from the vendors (not independent)

Each vendor ran these itself. The same benchmark gives other numbers than at Vals, and each vendor is first in its own table.

| Benchmark | Source | Opus 5.6 | Sonnet 5.6 | Fable 5.2 | `gpt-6.3-astra` | `gpt-6.2-sol` | `gemini-4-neon` | `gemini-helium` |
|---|---|---|---|---|---|---|---|---|
| Terminal-Bench 4.1 | [Anthropic, 2026-12-21](https://www.anthropic.com/news/claude-opus-5-6) | 73.0 % | 67.9 % | 68.0 % | 67.3 % | 61.5 % | 65.2 % | 60.0 % |
| FrontierCode 2.0 Main | Anthropic, 2026-12-21 | 57.6 % | 52.1 % | 50.2 % | 44.1 % | 43.8 % | 46.2 % | 37.0 % |
| Terminal-Bench 4.1 | [OpenAI, 2026-12](https://openai.com/index/introducing-gpt-6-3-astra/) | not there | not there | 65.8 % | 67.3 % | not there | 61.2 % | not there |
| FrontierCode-AA 2.0 | OpenAI, 2026-12 | not there | not there | 48.8 % | 48.4 % | not there | 44.4 % | not there |

The page of OpenAI has no date. News sites give 2026-12-11 for the release.

## Why this match (judgment)

- **`strong` -> `gpt-6.3-astra`.** It is the top model of OpenAI, as Opus 5.6 is the top model that shipit uses. It is first on both Vals lists, 4.5 and 4.8 points above Opus 5.6. Planning and review are the steps where a wrong answer costs most. `gpt-6.2-astra` has the same price and lower numbers, so it is no alternative.
- **Its cost.** One token costs 2 times the price of Opus 5.6, and one Vals task cost 2.2 to 2.9 times as much. On a ChatGPT plan this uses the limit faster.
- **Its weak point.** On SWE-bench Multimodal it has 43 % against 62 % for Opus 5.6. A review of a page from a screenshot can be worse.
- **`standard` -> `gpt-6.2-sol`.** It has the same price as Sonnet 5.6. It is 4.5 points below Sonnet 5.6 on Terminal-Bench 4.1 and 3.8 points below on Vibe Code Bench, and one task cost less. OpenAI names it its model "for everyday work, from coding to powering agents at scale".
- **Gemini `strong` -> `gemini-4-carbon`.** Google names it its "strongest reasoning model" for "complex software engineering". It has the price of Opus 5.6. This is only medium sure: `gemini-4-neon` has the same Terminal-Bench number (63.64 % against 64.14 %), a better Vibe Code Bench number and a lower price.
- **Gemini `standard` -> `gemini-4-neon`.** Its numbers are the ones of Sonnet 5.6 (63.64 % and 80.23 % against 62.63 % and 83.29 %). Its price is 1.5 times the price of Sonnet 5.6. `gemini-4-hydrogen` costs less than Sonnet 5.6, but it is 9 points below on Terminal-Bench 4.1.
- **The small model.** `gpt-6-luna` has the price of Haiku 5.5. `gemini-helium` is the smallest Gemini model with a description for agents, and costs 15 times as much.
- **The top model.** OpenAI and Google have no model above `gpt-6.3-astra` and `gemini-4-carbon`. `gpt-6.3-astra` has the price of Fable 5.2.

### Reasoning effort (a recommendation, not in `rules/providers.json`)

Codex 0.166.0 starts both OpenAI models with the effort `low`. No list above says which effort gave its number, so this is judgment:

| Level | Recommended effort for Codex | Why |
|---|---|---|
| `strong` | `high` | A plan or a review is read one time and decides much |
| `standard` | `medium` | OpenAI says that `medium` is the usual effort for daily work |

shipit home sends no effort, so Codex uses the one of `~/.codex/config.toml`, or `low`.

## Gemini, ready to copy

Do not copy this before the two conditions below are true. An entry with no program is a choice that fails.

```json
"gemini": {"name": "Gemini", "program": "agy", "models": {"strong": "gemini-4-carbon", "standard": "gemini-4-neon"},
 "usd_per_million": {
  "gemini-4-carbon": {"input": 4, "cached": 0.2, "output": 20},
  "gemini-4-neon": {"input": 3, "cached": 0.15, "output": 15},
  "gemini-helium": {"input": 1.5, "cached": 0.075, "output": 7.5}
 }}
```

1. Install the program. The terminal program of Google is the Antigravity CLI, with the command `agy`. It is not on this Mac (2026-12-28).
2. Write an adapter. shipit has one for Claude and one for Codex, and shipit home has one client for each (`home/claude_client.py`, `home/codex_client.py`).

What the adapter can build on ([Antigravity CLI, headless mode](https://antigravity.google/docs/cli/headless), read 2026-12-28):

- It runs with no terminal window: `agy -p "<prompt>"`. The answer goes to stdout.
- `--output-format stream-json` gives one JSON event in each line (`init`, `step_update`, `result`). With `--input-format stream-json` one process stays open for more messages, as shipit home needs.
- `--model <slug>` selects the model. `agy models` lists the slugs. The page shows slugs with the effort in the name, for example `gemini-4-carbon-high`. So the names in the entry above can need this ending.
- `--conversation <id>` continues a conversation. `--sandbox` limits the commands.
- It uses the saved login. Sign in one time in a terminal with `agy`. With no login it ends with `authentication required`.
- Not checked on this Mac: none of this ran here. One report on GitHub says that `agy -p` did not end in a session with no terminal.
