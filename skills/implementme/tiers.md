---
name: tiers
version: "1.0.0"
---

# Question tiers (read by /irs:grill, /irs:architecture, /irs:ready, /irs:implementme; by the shipit subagents only for a gap)

Two settings say how many questions the owner answers: `edge-cases` and `flow`. The owner makes the core decisions. Claude decides the smaller gaps. A lower tier removes the question, never the work: each gap still gets an answer, code and a test.

Why (owner): "once i make the core security and application decisions, filling in the tinier gaps im not concerned with for the most part".

## The settings
- Files: `$(git rev-parse --git-common-dir)/irs-edge-cases` and `irs-flow`. Each holds one word: `all`, `key` or `core`. They are inside `.git`: never committed, this clone only.
- No file, or another word -> `key`. So `key` is the default in each repo, also a new one. Never create a file for the default.
- Read both: `c=$(git rev-parse --git-common-dir); for s in edge-cases flow; do v=$(cat "$c/irs-$s" 2>/dev/null); case "$v" in all|core) ;; *) v=key;; esac; echo "$s: $v"; done`
- Args `edge-cases all|key|core` and `flow all|key|core` -> write the word to the file, then continue the skill. Only these exact forms are settings: "flow" in other text is the user's own word. Only the user changes a setting.
- plan.md is in another repo (`plan=<path>`) -> read the settings of that repo (`git -C <its folder> rev-parse --path-format=absolute --git-common-dir`).

## Always ask (each tier, before you look at the tier)
1. Security: auth, who can see or do what, untrusted input, secrets, personal data.
2. Money: payments, prices, refunds and balances in the app, and anything that can give the owner a bill (a paid service, a spend limit).
3. Data loss: anything that can lose or corrupt user data, or drop a field that the app cannot get back.
4. Expensive to reverse: a choice that needs a data migration, a rewrite, or a change by callers outside the repo to undo. Typical: data model, public interface, hosting.

A topic only near this list is not on it. "Which error text does the login page show?" is not a security question. Not sure that a gap is on the list -> ask.

## Edge cases
An edge case is an unusual situation: empty or wrong input, a duplicate, a limit, a service that is down, two things at once.

| Tier | Ask about |
|---|---|
| `all` | Each edge case you find that this chunk's work needs. |
| `key` | An edge case only when both are true: it is likely in normal use, and the possible answers give the user a clearly different app. |
| `core` | Only the always-ask list. |

Recipe app: "What if a title has 500 characters?" -> `all`. "What if someone saves the same recipe twice?" -> `key`. "Who can open a private recipe?" -> each tier.

## Flow
Flow is what a person does in the app, step by step, and what happens next.

| Tier | Ask about |
|---|---|
| `all` | Each step, and the UI details (layout, navigation, controls, gestures, keys, style, labels). |
| `key` | The main path, and each choice that changes what a person can do. No UI details. |
| `core` | Only the main path, start to end. Confirm it in one question. No UI details. |

Recipe app: "Where does the Save button go?" -> `all`. "Can someone edit a recipe after they share it?" -> `key`. "Someone pastes a link and gets a saved recipe. Correct?" -> `core`.

## What the tiers do not change
- What the user said always wins, at each tier. The user asks about a gap -> discuss it.
- A technical choice (library, service, interface, test setup) is not an edge case and not flow. Its own skill says when to ask.
- A whole capability that Vision needs and no item gives is not a gap to fill. Ask.

## Picks
A gap below the tier: choose the option you would recommend. Prefer the simplest one that is safe and easy to change. Do not ask. Not sure if a gap is above or below the tier, and it is not on the always-ask list -> choose it yourself.
- A pick never adds a feature. It only says how a thing the user asked for behaves.
- Write the pick into the action item that builds it, before `| done:`, with `(edge pick)` or `(flow pick)` after it. A UI detail gets `(UI pick)`. Example: `a second save of the same link opens the saved recipe (edge pick)`.
- A pick is not a decision: no D-n, no ADR. Never write it as the user's words.
- A chunk's Questions can hold older questions. At the start of the session, turn each one below the tier into a pick, and remove it from Questions.
- The final reply lists each new pick in one line: "I chose these. You do not need to answer. Tell me which ones to change." The user changes one -> edit the item and remove its mark.

## Status line
The final reply of grill, architecture and ready has this line: `question tiers: edge-cases <tier>, flow <tier> (change: edge-cases all|key|core, flow all|key|core)`.
