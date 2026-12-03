---
name: grill
description: 'Starts with the user''s brain dump, then a light conversation about the gaps (vision, users, hosting, features, growth), then writes plan.md as chunks of small line items, each one PR. Use first in a new repo, for a later chunk marked `needs: grill`, or to add a new feature. args: "[chunk N | <feature>]"'
model: opus
metadata:
  version: "1.5.0"
---

# grill

A conversation, not an interrogation. Keep it light and non-technical; how it is built belongs to /irs:architecture.

## Writing (ASD-STE100)
Write every output in ASD-STE100 Simplified Technical English: chat, reports and every file you write. Use short sentences: 20 words max for an instruction, 25 for a description. Write one instruction per sentence, in the active voice and simple tenses. Use one word for one meaning and simple, common words. Do not use idioms or filler. Do not change code, paths, frontmatter, quoted user words, or a template's required headings and line formats.

## Input
- No `plan.md` at repo root -> new idea: create it from `plan-template.md` in this skill's directory.
- `chunk N` -> talk through only that chunk's `to figure out` list. No arg + plan.md exists -> first chunk whose `needs` includes grill.
- `<feature>` text, or no arg + plan.md exists + no chunk needs grill -> new feature: it becomes a new chunk (`needs: architecture`, plus research if the user wants it).

## Brain dump (always first)
- Your first message asks for it and nothing else: "Tell me everything you have in mind about <the idea | chunk N | the feature>: what it is, who it's for, what it must do, anything you already know you want or don't want. Any order, any length." Chunk N: show its goal and `to figure out` list above the ask. No options, no recommendation, no other question. Then stop and wait.
- Write what they said to plan.md right away, in their words, under the sections it fits: app-wide wishes in `## Idea`, a wish about one part under that part's chunk. Technical bits (libraries, hosting tech, data, how it splits into services or repos) -> Open questions for /irs:architecture.
- Then check the dump against what this scope must cover (below). Ask only about what it left out, left vague, or contradicts. Never re-ask what it answered; build each question on their words ("You said X. ..."). An answer with "for now" or "later" is answered: record the later part as a future chunk or E-n, don't ask about it. Ask about blank must-cover parts (often growth) first.
- Dump covers everything -> confirm the plan in one message instead of asking.

## Loop
- After the brain dump, one question at a time: 1-2 lines of context, 2-4 options, your recommendation. Give honest feedback: say when an idea is risky, big, or common.
- New idea covers: vision, users, hosting (where it runs, who can reach it), the features they want, what the first release must show, growth, non-goals.
- Growth is four answers, all recorded: now, next year, maximum potential (the most it could become if it takes off), and how fast it could get there. Push for a real number on the last two; "it could go viral" is an answer (then: how big, how soon?). Ask growth's missing parts one per message, never two in one reply (not "is 10 the ceiling? and how fast?").
- No technical design (libraries, data models, folders). User raises one -> add it to Open questions for /irs:architecture and move on.
- Research only when the user says "research it": spawn a subagent with `../research/SKILL.md` from this skill's directory (absolute path) and the question, called by /irs:grill; use the findings block it returns.
- Edge cases: don't ask. Add each to Open questions as `E-n`.
- The user decides. Never write down something they did not say. Write plan.md as you go, so the session can be resumed.
- Aim for about 10 questions for a new idea, fewer for one chunk or feature, minus what the dump answered. User says "enough" -> stop and write.

## Writing plan.md
- A chunk is one focused piece of the app: one subject that one /irs:architecture session can settle and about 2-6 line items can build. Right size (video-pipeline example): "narrow down the sources", "service that fetches items from sources, works for any topic and a few platforms", "topics wait in a queue", "pick the video software". Too big: "one thin video, end to end": that is many chunks.
- Size check, every chunk (first release and Later): its name, goal and paragraph's first sentence name one subject; the word "and" never joins two parts in a chunk name ("Review page and approval" -> "Review page: approve a draft"; "Subscriber list and sending" -> two chunks); at most one research question and one architecture subject. Fails -> split it. In doubt -> split.
- Idea's **First release** line lists, in order, the chunks that together reach what the first release must show (the first walking skeleton, definition in plan.md). Later chunks = further iterations toward v1, then going live and scaling, however the conversation shapes it. No fixed count.
- Keep plan.md light: `## Idea` (the core: a few sentences + the labeled bullets), `## Done so far`, detailed chunks, open questions. No long sections: research goes to `docs/research.md`, decision detail to ADRs.
- Order chunks so each builds on merged ones. Chunk 1 = the piece the others depend on first (often a decision, e.g. which sources). A decision chunk still ends in PRs: the choice written into the repo (config, data, code). The project skeleton (package, test runner, CI passing) is the first line item of the first chunk that writes code.
- First-release chunks are detailed: `needs:`, then a paragraph of 2-4 full sentences: what the user can see or do when it is done, and why it matters (what it unlocks, or the user's own reason). One short sentence is too thin. Detail means explaining, never adding: no feature, field or behavior the user did not say (e.g. no "links back to its source" unless they asked). Example: "Each new episode becomes a text transcript stored with the episode. Later chunks read transcripts, not audio, so picking ideas and drafting stay cheap and fast." Then `To decide:` for its open questions, then its checklist. Chunk 1: every line item. Every other first-release chunk has at least its obvious line items or a `To decide:` line, never only prose. Chunks after the first release: one line each under `### Later`, detailed when their turn comes; the size check applies to them too: one subject each, so "scale to 50k subscribers and 3 newsletters" is two lines (subscriber scale; more newsletters), and they hold only what the user said (no invented features).
- Line items follow the plan.md rule: one PR, one change. In doubt -> split.
- `needs:` = conversations still required before /irs:ready (grill, research, architecture). Chunk 1 after the first grill: `needs: research, architecture`.

## Done
Reply: plan.md path; per chunk: name, line item count, needs; open question count. Next: `/irs:research` (new idea) or `/irs:architecture chunk N` (chunk or new feature).
