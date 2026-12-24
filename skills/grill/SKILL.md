---
name: grill
description: 'The "what" conversation. First time (no plan.md): your brain dump, then questions until every plan.md header except Chunks is answered (vision, users, hosting, growth, non-goals, done so far); writes plan.md and docs/brain-dump.md, no chunks (the first /irs:architecture writes those). Not first time (`chunk N`, no arg, or a new `<feature>`): your brain dump about one chunk, then questions until its action items are known step by step. args: "[chunk N | <feature>] [learn on|off] [edge-cases all|key|core] [flow all|key|core]"'
model: opus
disable-model-invocation: true
metadata:
  version: "2.15.0"
---

# grill

A conversation, not an interrogation. Grill is the "what"; how it is built belongs to /irs:architecture.

## Writing (ASD-STE100)
Write every output in ASD-STE100 Simplified Technical English: chat, reports and every file you write. Use short sentences: 20 words max for an instruction, 25 for a description. Write one instruction per sentence, in the active voice and simple tenses. Use one word for one meaning and simple, common words. Do not use idioms or filler. Do not change code, paths, frontmatter, quoted user words, or a template's required headings and line formats.


## Learn mode
Test the flag in your first Bash call: `[ -e "$(git rev-parse --git-common-dir)/irs-learn" ] && echo 'learn: on' || echo 'learn: off'`. Flag on, or the args have `learn on|off` -> read `../implementme/learn.md` from this skill's directory and follow it: handle the arg, and give each question its notes (section "Notes in a question"). Every final reply starts with the learn mode line.

## Question tiers
Read `../implementme/tiers.md` from this skill's directory at the start of each session, and run its command. It says which edge cases and which steps of the flow you ask about, and which ones you pick. It wins over each "ask" rule below. Handle the args `edge-cases <tier>` and `flow <tier>` as it says. The final reply has its status line.

## What a chunk is
With a plan.md, read `plan-rules.md` in this skill's directory first: it has the exact form of a chunk, an action item and its marks.
A chunk is one focused part of the project. plan.md lists the chunks under `## Chunks`, in build order.
- A chunk is one capability: something the user can see or check when it is done (a component, an integration, one decision, or the first release). It can join related subjects that one grill session and one architecture session can settle. Two unrelated capabilities make two chunks.
- Size: 2-10 action items, each one feature (owner tasks not counted), so the user can review the chunk's plan commit (plan.md and ADRs) in about one hour. One action item -> merge the chunk into a related chunk next to it. Exceptions: a decision chunk, a new-repo chunk, the first release. More than 10 -> split.
- Each chunk builds on the chunks before it.
- A chunk has: a header `### Chunk N: <name> | status: <status>`, a description, its Questions, two session items (`Grill session`, `Architecture session`) and its action items.
- The description tells what the chunk is for and what it must figure out and produce.
- Status: `draft` -> `ready` (the user approves it with /irs:ready) -> `done` (its last action item is merged).
- A chunk gets most of its action items in its own grill and architecture sessions. A later chunk can already hold action items for things the user asked for (see Rules).

## Rules (every session)
- The user decides. plan.md holds only what the user said or picked: no outside sources, no choices of your own (except marked picks, next two rules), no guesses. Anything else you don't know is a question: ask it.
- UI details are yours to pick (owner rule), except at `flow all`: then ask. A UI detail = how a screen looks and is used: layout, navigation, controls, gestures, keys, style, labels. Follow `## UI preferences` in plan.md. Where it says nothing, pick the option you would recommend, and do not ask. Write the pick into the action item that builds it, with `(UI pick)` after it.
- Edge cases and flow below the tier are also yours to pick (Question tiers). Still ask what the app does, which data it shows or stores, the always-ask list, and each design or implementation choice.
- Read `../implementme/asking.md` from this skill's directory at the start of each session. It has the form of each question. Give honest feedback: say when an idea is risky, big, or common.
- Research: you have no web tools. The research agent has them, and its own rules.
  - A question or an option needs a fact from the web -> ask the research agent before you ask the owner. Such facts: what exists, what is current or new, how a thing is usually done, a limit, a price, a login method. Do not answer from memory. Do not use `curl` for it.
  - First look in `docs/research/`: an earlier file can have the answer.
  - Say in one line what you look up. Then run it with Bash, timeout 600000. Not done in that time -> run it in the background. Put questions that depend on each other in one run:
    ```
    python3 <this skill's dir>/../research/ask.py --by grill --file docs/research/<YYYY-MM-DD>-<slug>.md <<'Q'
    Question: <one exact question>
    Context: <users; growth now, next year, maximum and how fast; hosting>
    Decisions that limit the answer: <D-n and its rule, or none>
    Q
    ```
  - It prints the options, the recommendation and the terms to explain. Build your question to the owner from them, with the links. Read the file only for a detail that you need.
  - It fails -> tell the owner, and ask the question with "not checked" on each such fact.
  - No fact from the web is needed (what the owner wants, a rule of this app) -> no research.
- Technical design (libraries, data models, folders) the user raises: don't discuss it. Note it as a question on the chunk whose /irs:architecture session will settle it (first time: in the reply, for the first /irs:architecture).
- A thing the user wants or decides becomes an action item. It goes into this session's chunk if it belongs there. Else it goes into the chunk where it fits. First time (no chunks yet): it stays in docs/brain-dump.md, and the first /irs:architecture puts it into a chunk.
- Stored data is output: each field this service stores is returned by its own API or used by its own later code, through an action item. Design the API around this service's job, never around a named caller (callers pick what they need; config joins services). Outside data (a feed, an API response): list the fields it gives. A field this service's job needs and the plan drops for good -> ask.
- Answer ahead: the user can answer while items build. An answer needs a thing that an unchecked item T-x will add (a field, an endpoint, a behavior) -> do not wait for T-x. Ask the question with the line of T-x and its decisions as the fact. Then end the line of each action item that uses the fact with `(after: T-x) (rests on T-x: <the fact in one sentence>)`. Example: `(rests on T-12: it returns the topic id in the JSON)`.
  - Write one mark for each T-x or D-x, in exactly this form. `ahead.py` cannot read another form.
  - The fact is a decision that can change, here or in another repo -> `(rests on D-x: <fact>)` or `(rests on <repo> D-x: <fact>)`.
  - State a behavior or an interface, never a file name. The planning session of the item checks the fact, and asks the user again only when it is not true.
  - The plan does not say the fact, or only a real result can show it -> keep the question in Questions and name T-x in it. T-x is checked -> read the code, and write no mark.
- Write files as you go so the session can be resumed. User says "enough" -> stop and write.
- Cleaned brain dump = the user's words with grammar, spelling and punctuation fixed and sentences made neater. Same order, same meaning; nothing added, removed, merged or reinterpreted.

## Which session
- No plan.md at repo root -> **First time**.
- plan.md exists -> **Not first time**.

## First time (no plan.md)
Goal: every plan.md header except Chunks answered, plus the cleaned brain dump. No chunks, no action items, no decisions.
1. First message asks for the brain dump and nothing else: "Tell me everything you have in mind about the idea: what it is, who it's for, what it must do, anything you already know you want or don't want, also how it should look. Any order, any length." No options, no other question. Stop and wait.
2. Write `docs/brain-dump.md`: `# Brain dump`, then `## First session (<date>)` and the cleaned dump.
3. Create plan.md from `plan-template.md` in this skill's directory. Fill each header from the dump, in the user's words. What the app must do goes in Vision. Where it runs and who can reach it goes in `docs/hosting.md` (create it with `# Hosting` when it is missing, and add its line to `docs/README.md`), never in plan.md.
4. Check the dump against Vision, Users, Growth, Non-goals, UI preferences, and Hosting (where it runs, who can reach it). Ask only about what it left out, left vague, or contradicts; blank headers first (often Growth). Build each question on their words ("You said X. ..."). Never re-ask what the dump answered.
   - Growth is four answers, all recorded: now, next year, maximum potential (the most it could become if it takes off), and how fast it could get there. Push for a real number on the last two; "it could go viral" is an answer (then: how big, how soon?). Ask one missing growth part per message, never two in one reply (not "is 10 the max? and how fast?").
   - UI preferences: the dump names none -> write `- none: Claude picks`. Do not ask.
   - An answer with "for now" or "later" is answered: record the later part under its header in the user's words.
5. Dump covers every header -> confirm the plan in one message instead of asking.

### Done (first time)
- Report: plan.md and docs/brain-dump.md paths, the headers you filled, anything left open.
- Next: `/irs:research` (optional idea check), then `/irs:architecture`. It writes the chunks.

## Not first time (plan.md exists)
Start (a `/irs:shipit` run can merge PRs while this session goes):
1. Bring local main up to date, and keep the plan edits that are not committed: `git checkout main && git fetch && git merge --ff-only --autostash origin/main`.
2. The command fails, or `git diff --name-only --diff-filter=U` prints a file -> stop. Show the error or the files that conflict. Do not fix them. With a conflict, the edits are also in `git stash list`.
3. `git branch --list 'plan-chunk-*'` names a chunk that plan.md shows as `draft` -> stop: "Merge the plan PR of chunk N first." Its ids and its text are not on main yet. The user closed that PR -> ask first: the branch holds the answers of chunk N. They do not want them -> `git branch -D plan-chunk-N`.

Pick the chunk:
- `chunk N` -> chunk N.
- No arg -> the first chunk whose `- [ ] Grill session` is unchecked.
- `<feature>` text -> add a new chunk at the end of `## Chunks`: name, description in the user's words, the two session items. Then use that chunk.
- plan.md has no chunks -> reply: run `/irs:architecture` first (it writes the chunks). Stop.

Then run these steps on that chunk:

Goal: the chunk's action items, in as much step-by-step detail as the conversation gives.
1. First message: show the chunk's description, its questions and its action items, then ask only: "Tell me everything you have in mind about this chunk: what should happen, step by step, what you want or don't want. Any order, any length, or 'nothing'." The chunk has a screen -> write "what you want or don't want, also how it should look" in that sentence. Never ask about UI preferences in a separate question (at `flow all`, step 3 asks). Stop and wait.
2. Append the cleaned dump to `docs/brain-dump.md` under `## Chunk N: <name> (<date>)`. Add each new UI preference to `## UI preferences` in plan.md. Old plan.md without that header -> add it after Non-goals.
3. First sort the chunk's questions, and each gap you see, with the question tiers. Ask only the ones that the tier gives to the user. Pick the rest. Continue until each question has an answer or a pick, and what happens in the chunk is clear: what the user sees or gets, what goes in and comes out. Do not ask how it is built.
4. Write the action items from what the user said, in order, after the two session items: `- [ ] T-n: <short name>: <what it adds, in plain words> so <why: what it unlocks or which part of the description it serves> | done: <what the user can see, run or check once it is merged>`. One PR per feature, end to end (plan-rules.md): store a field and return it in one item, not two; split only past the size limit. Put a blank line between two item lines. Name the concrete thing (which topic, which page, which data), not a category; no bare noun lists. Every detail traces to the conversation, except a marked pick.
   - Too vague: `T-9: Endpoint to read stored items per topic`
   - Clear: `T-9: Read stored items: an endpoint returns one topic's stored items, newest first, so the idea step and later consumers read them without touching storage | done: asking for topic "ai" returns the items T-7 stored`
5. Questions: an answered one leaves the chunk (its answer lives in the description or an action item). One this chunk doesn't need -> move it to the chunk that does. One this chunk needs and the user left open -> keep it; /irs:ready blocks on it.
6. Update the description if the conversation changed what happens. Tick `- [x] Grill session`.

### Done (not first time)
- Report: chunk name, action items added, each pick in one line (UI, edge, flow), questions answered / moved / still open.
- Next: `/irs:architecture chunk N`. If shipit opened this window: type `/exit`, and that session starts here by itself.
