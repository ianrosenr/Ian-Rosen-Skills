---
name: architecture
description: 'The "how" conversation. First time (plan.md has no chunks): settles with you the versions (each one works from start to end), how many chunks the project takes and what each one, at its core, will figure out and build: a header + description per chunk and its grill + architecture session items; the step-by-step action items come later. Not first time (`chunk N` after its grill, `T-n`, or no arg): decides what the chunk needs to be built, writes an ADR per decision, updates the decision map/table/log, and completes the action items, sets the chunk''s Architecture page line (rework or skip), and on rework ends with an architecture page + diagram item. args: "[chunk N | T-n] [learn on|off] [edge-cases all|key|core] [flow all|key|core]"'
disable-model-invocation: true
metadata:
  version: "2.33.0"
---

# architecture

## Writing (ASD-STE100)
Write every output in ASD-STE100 Simplified Technical English: chat, reports and every file you write. Use short sentences: 20 words max for an instruction, 25 for a description. Write one instruction per sentence, in the active voice and simple tenses. Use one word for one meaning and simple, common words. Do not use idioms or filler. Do not change code, paths, frontmatter, quoted user words, or a template's required headings and line formats.


## Learn mode
Test the flag in your first Bash call: `[ -e "$(git rev-parse --git-common-dir)/irs-learn" ] && echo 'learn: on' || echo 'learn: off'`. Flag on, or the args have `learn on|off` -> read `../implementme/learn.md` from this skill's directory and follow it: handle the arg, and give each question its notes (section "Notes in a question"). Every final reply starts with the learn mode line.

## Question tiers
Read `../implementme/tiers.md` from this skill's directory at the start of each session, and run its command. It says which edge cases and which steps of the flow you ask about, and which ones you pick. It wins over each "ask" rule below. Handle the args `edge-cases <tier>` and `flow <tier>` as it says. The final reply has its status line.

## What a chunk is
Read `../grill/plan-rules.md` from this skill's directory at the start of each session: it has the exact form of a chunk, an action item and its marks, and the rule of the versions. Read `docs/decisions.md` in full: it holds each decision in force.
A chunk is one focused part of the project. plan.md lists the chunks under `## Chunks`, in build order.
- A chunk is one capability: something the user can see or check when it is done (a component, an integration or one decision). It can join related subjects that one grill session and one architecture session can settle. Two unrelated capabilities make two chunks.
- Size: 2-10 action items, each one feature (owner tasks not counted), so the user can review the chunk's plan commit (plan.md and ADRs) in about one hour. One action item -> merge the chunk into a related chunk of the same version next to it. Exceptions: a decision chunk, a new-repo chunk. More than 10 -> split.
- Each chunk builds on the chunks before it.
- A chunk has: a header `### Chunk N: <name> | status: <status> | version: <N>`, a description, its Questions, two session items (`Grill session`, `Architecture session`) and its action items.
- The description tells what the chunk is for and what it must figure out and produce.
- Status: `draft` -> `ready` (the user approves it with /irs:ready) -> `done` (its last action item is merged).
- A chunk gets most of its action items in its own grill and architecture sessions. A later chunk can already hold action items for things the user asked for (see Rules).

## Core principle
Build the simplest thing that fits now and can reach `## Growth`'s maximum potential faster than the app could grow there. Every question's options include the simplest one; recommend it unless its path to the maximum is too slow (a data migration or rewrite when growth could come in weeks), and then say so and recommend the next option up. Record each decision's growth path and its trigger in the ADR.

## Rules (every session)
- Read `../implementme/asking.md` from this skill's directory at the start of each session. It has the form of each question.
- The user decides. Offer options with your recommendation; write down only what the user picked or said (except marked picks, next two rules). No outside sources and no guesses in plan.md: anything else you don't know, ask.
- UI details are yours to pick (owner rule), except at `flow all`: then ask. A UI detail = how a screen looks and is used: layout, navigation, controls, gestures, keys, style, labels. Follow `## UI preferences` in plan.md. Where it says nothing, pick the option you would recommend, and do not ask. Write the pick into the action item that builds it, with `(UI pick)` after it.
- Edge cases and flow below the tier are also yours to pick (Question tiers). Still ask what the app does, which data it shows or stores, the always-ask list, and each design or implementation choice.
- Defaults to offer: Python 3.12+, uv, pytest, pytest-xdist with `-n 4`, unless the user picks otherwise. Use the services the user agreed to in `docs/research/` (and an old `docs/research.md`), and the earlier findings there.
- A thing the user wants or decides becomes an action item. It goes into this session's chunk if it belongs there. Else it goes into the chunk where it fits. A decision also gets its D-n and ADR (Write).
- Stored data is output: each field this service stores is returned by its own API or used by its own later code, through an action item. Design the API around this service's job, never around a named caller (callers pick what they need; config joins services). Outside data (a feed, an API response): list the fields it gives. A field this service's job needs and the plan drops for good -> ask. The ADR's `exposed by:` line names the endpoint or later code and its T-n.
- Answer ahead: the user can answer while items build. An answer needs a thing that an unchecked item T-x will add (a field, an endpoint, a behavior) -> do not wait for T-x. Ask the question with the line of T-x and its decisions as the fact. Then end the line of each action item that uses the fact with `(after: T-x) (rests on T-x: <the fact in one sentence>)`. Example: `(rests on T-12: it returns the topic id in the JSON)`.
  - Write one mark for each T-x or D-x, in exactly this form. `ahead.py` cannot read another form.
  - The fact is a decision that can change, here or in another repo -> `(rests on D-x: <fact>)` or `(rests on <repo> D-x: <fact>)`.
  - State a behavior or an interface, never a file name. The planning session of the item checks the fact, and asks the user again only when it is not true.
  - The plan does not say the fact, or only a real result can show it -> keep the question in Questions and name T-x in it. T-x is checked -> read the code, and write no mark.
- A decision that replaces or amends D-x -> `grep -n 'rests on D-x:' plan.md`. The new decision makes a fact false -> ask that question again now.

## Brain dump (first message of every session)
- First time: show plan.md's Vision and Growth in two lines. Not first time: show the chunk's description, questions and action items. Then ask only: "Tell me everything you already have in mind for how to build this: tech you want or don't want, constraints, things you've used before, worries. Any order, any length, or 'nothing'." No options, no other question. Stop and wait.
- Append the cleaned dump (grammar and neatness only, same meaning) to `docs/brain-dump.md` under `## Architecture: <first session | chunk N> (<date>)`.
- Decide or discuss: never record a D-n or ADR from how confident the user sounds. Only an explicit "I've decided", "that's final", "lock it in" (or the user picking one of your offered options) is a decision. Anything else, however firm ("use Postgres", "we could...", "I think X makes sense"), ask: "Is <X> a decision you've made, or something to discuss?" Decided -> confirm in one line, record D-n + ADR (Write). Discuss -> it becomes a question in the loop.
- Everything after shapes around it: research targets what the dump left open, options include what they named, questions skip what it answered.

## Research (before each question that needs it)
- Research: you have no web tools. A question or an option needs a fact from the web (what is current, new or standard, a limit, a price, a login) -> ask the research agent before you ask the owner. Never answer it from memory. First look in `docs/research/`.
  ```
  python3 <this skill's dir>/../research/ask.py --by architecture --file docs/research/<YYYY-MM-DD>-<slug>.md <<'Q'
  Question: <one exact question>
  Context: <users; growth now, next year, maximum and how fast; hosting>
  Decisions that limit the answer: <D-n and its rule, or none>
  Q
  ```
  Bash timeout 600000. It prints a short answer: use its options and links in your question. It fails -> say so, and write "not checked" at each such fact.
- Link the findings from the ADRs.

## Which session
Input: repo-root `plan.md`.
- plan.md has no chunks -> **First time** (the whole project).
- plan.md has chunks -> **Not first time**.

## First time (plan.md has no chunks)
Goal: the chunk headers and descriptions from now to project completion: how many chunks, and what each one at its core will figure out and build. Not how: no action items, no step-by-step detail (each chunk's grill and architecture sessions write those and answer its gaps).
- Work from plan.md, `docs/brain-dump.md` and this conversation only.
- Versions first (plan-rules.md, `Versions`). Propose the list of versions in one message, before any chunk. Say in one line what the user can do after each version. Repeat until the user agrees. Then ask about the risk of the late work, once (the exception in that section), and record the answer.
- Then propose the chunk list in one message: name, version and one line each, in build order. Each chunk must match **What a chunk is**. The user edits, splits, merges, reorders; repeat until they agree.
- Size: a chunk is one capability that one session can settle. Right size (video-pipeline example): "collect the sources" (pick them and fetch them), "pick the video software". Too small: "add a network policy" (one PR: put it in the chunk that deploys the service). Too big: "build the whole video pipeline": that is many chunks. In doubt between too small and right, merge. Each version works from start to end when its last chunk is done. No chunk only joins what earlier chunks built.
- Check before you propose or write the list: each chunk is one capability. No "setup", "misc" or "foundation" chunk: a chunk of version 1 also gives something that the user can open or check on the real infrastructure. No chunk that one action item builds (exceptions above). Merge, split or rename a chunk that fails.
- Repos: settle how many repos the project needs and what each repo owns (Decide or discuss; record D-n + ADR). Each new repo gets its own chunk: create the repo, then run its first `/irs:grill` and `/irs:architecture`. Put that chunk after every chunk it depends on, in the version where this project first needs the repo. One chunk per new repo: never one chunk for several repos, never a "setup and repos" chunk. A chunk built in another repo gets `| repo: <name>` at the end of its header.
- Then, per chunk, the description: what this chunk is for and what it must figure out and produce, from what the user has said; enough for its grill and architecture sessions to write the step-by-step action items. A description explains; it never adds. Do not write a feature, field or behavior that the user did not say. Ask only when the chunk's core purpose or its boundary with another chunk is unclear. Don't chase details: gaps are answered in the chunk's own sessions. Never a topic the user didn't raise, never your suggestion or default written into plan.md (offer those in the conversation, record only the user's pick).
- Project-wide choices the user makes here (language, hosting shape) -> decisions (Write).
- Write the version lines and each chunk to `## Chunks` in the template format: `### Chunk N: <name> | status: draft | version: <N>`, description, `Questions` (if any), `- [ ] Grill session (/irs:grill chunk N)`, `- [ ] Architecture session (/irs:architecture chunk N)`.

### Done (first time)
- Report: the versions (what the user can do after each one), chunks written (name, version + one line each), decisions added, questions per chunk.
- Next: `/irs:grill chunk 1`.

## Not first time (plan.md has chunks)
Start (a `/irs:shipit` run can merge PRs while this session goes):
1. Bring local main up to date, and keep the plan edits that are not committed: `git checkout main && git fetch && git merge --ff-only --autostash origin/main`.
2. The command fails, or `git diff --name-only --diff-filter=U` prints a file -> stop. Show the error or the files that conflict. Do not fix them. With a conflict, the edits are also in `git stash list`.
3. `git branch --list 'plan-chunk-*'` names a chunk that plan.md shows as `draft` -> stop: "Merge the plan PR of chunk N first." Its ids and its text are not on main yet. The user closed that PR -> ask first: the branch holds the answers of chunk N. They do not want them -> `git branch -D plan-chunk-N`.

Pick the scope:
- `chunk N` -> chunk N.
- `T-n` -> one action item marked `(needs: architecture)`.
- No arg -> the first chunk whose `- [ ] Architecture session` is unchecked.
- The chunk's `- [ ] Grill session` is unchecked -> reply: run `/irs:grill chunk N` first. Stop.

### The loop
- An old plan, as `Old plan` in plan-rules.md says -> follow that part first, before the questions of the chunk.
- First sort the chunk's Questions with the question tiers. Pick each one below the tier.
- Ask only what blocks this chunk's action items. The options include the simplest one.
- Edge cases of this chunk: the `edge-cases` tier says which ones you ask about. You pick the rest.
- Edge cases and nice-to-knows for a later chunk: don't ask. One above the tier -> add it to that chunk's Questions. One below the tier -> leave it out: that chunk's sessions pick it.
- Always ask (never defer, at each tier): the always-ask list in `tiers.md` (security, money, data loss, expensive to reverse).
- One-way doors (data model, public interface, hosting, security model): probe harder; say the reversal cost.
- An action item turns out to need its own architecture conversation (new component, new data, new outside service) -> mark it `(needs: architecture)` and move on.
- Aim for the fewest questions that let the work start. User says "enough" -> stop; what this chunk still needs stays in its Questions (/irs:ready blocks on it); the rest moves to the chunk that needs it.

### Check each (ask only what blocks)
- Layout: top-level folders (packages) and what each owns, drawn so an action item touches 1-2 folders. Mostly chunk 1, or when a chunk adds a folder.
- Data: what is stored, where, rough shape.
  - Design a stored shape from its inputs. Before a decision fixes a table, file format or API shape, list every input the plan will put into it, in all chunks (for example RSS feeds, X posts, transcripts).
  - Open a real sample of each input, or its official docs. List each field it gives.
  - For each field, the user picks: store it, or drop it with a reason. Record the picks in the ADR.
  - A later chunk that adds an input runs the same check before its first item. Any new field goes in one migration.
- Interfaces: CLI, API or UI entry points and their shapes (UI details: see Rules).
- Dependencies: which libraries and services.
- Security: trust boundaries, where secrets live, auth.
  - Login rule (owner): an outside service or tool offers a login that is not a static API key or personal access token (OAuth, OIDC or workload identity, or the service's own CLI or app login) -> recommend that login, whatever the setup work. This applies to the app, CI, deploys and scripts. Offer a static API key or personal access token only when the service has no other login. Record why in the ADR. The tokens that such a login issues and refreshes by itself are part of the login, not static keys.
- Testing: the test command (one command that runs all tests from the repo root), and what is faked. The command goes in `AGENTS.md` `## Checks`. It runs the unit tests and the integration tests: an integration test uses the app through its real entrance, with its real storage. Fake only outside services. Settle how the tests start that storage, on this computer and on GitHub.
- Running: how it runs and deploys (version 1: the real infrastructure, with the smallest app on it). First read `ianrosenr/pipeline-templates` README.md (`gh api repos/ianrosenr/pipeline-templates/contents/README.md -H "Accept: application/vnd.github.raw"`). It lists deployment decisions already made: shared chart options, backup storage, Postgres, SQLite backups. Use them; do not ask them again. A need the chart cannot meet -> an action item that changes the chart in `ianrosenr/homelab`, not app-owned Kubernetes files.
- States: a flow that moves between states (session, payment, sync, retries, jobs, multi-step forms) -> once its decisions are made, follow the repo's `.claude/skills/statechart/SKILL.md` (pstack's, added by /new-repo) with the user as the reader (missing -> tell the user to run `gh skill install backnotprop/pstack skills/statechart --dir .claude/skills` and commit it). Each bug path is an edge case. The tier or the always-ask list gives it to the user -> ask: change the design or accept it (D-n). Else fix it in the design yourself, and write its rule with `(edge pick)`. Agreed rules go in the flow's ADR under `## Rules in force` as `R-n: <rule>`; the flow's action items end with `(rules: NNNN/R-n)`.

### Done (not first time)
- Report: decisions added (id + one line), each new pick in one line (UI, edge, flow), ADR files written, action item count, questions left.
- Next: `/irs:ready chunk N`. It commits plan.md, the decisions and the docs to a plan branch and opens the plan PR. If shipit opened this window: type `/exit`, and that session starts here by itself.
- A file the session makes outside plan.md, `docs/adr/` and `docs/` (for example a saved test fixture) also goes in that plan commit, never in a side PR. Add a line for it to its folder's README.md.

## Write (every session)
- Decisions: write each one right away to two places, and nowhere else (the layout of an app is in `../../docs/project-files.md` from this skill's directory).
  - Its row in `docs/decisions.md`: `| <area> | D-n | <the full rule> | <links> |`, in the group of its area. D-n is the next free number. The file is missing -> create it from `decisions-template.md` in this skill's directory, and add its line to `docs/README.md`. plan.md still has a table `### In force` -> first move its rows there, word for word, and remove the part `## Decisions` from plan.md.
  - Its ADR (next point).
  - A row must let a planner obey the rule without the ADR. Write what is always done, what is never done, each limit with its number, and each exception. Do not write a title. The rule has a long numbered list -> put the list in the ADR under `## Rules in force`, and name it in the row.
  - Links, in the row of the newer decision only: `replaces D-x`, `amends D-x`, `builds on D-x`, separated by `; `, or `-`. A replaced decision loses its row.
  - A decision changes -> change its row first. A new decision that changes only a part of D-x -> correct the row of D-x too. Then run `python3 <this skill's dir>/../shipit/truth.py refs D-x` from the repo root, and read each line that it prints. Correct each line that is false now, in the same session.
- Core rule for each change (a limit, a login rule, a place that no code may touch) -> also one short line in `AGENTS.md` `## Always and never`, with its D-n. Keep that part under about 12 lines.
- Hosting (where it runs, who can reach it, deploy, data on disk) -> `docs/hosting.md`, not plan.md and not AGENTS.md.
- Another repo or a live system that items will need -> one row in `docs/outside-systems.md`: when you need it, and the command that reads the truth there. Write a fact only when no file holds it, with its date.
- ADRs: one file per decision made in this conversation, `docs/adr/<NNNN>-<slug>.md` (next free number, 4 digits), from `adr-template.md` in this skill's directory. Options considered = every option you offered, with its pros and cons. Why = the user's reasons. A decision that replaces an earlier one -> new ADR; set the old one's status to `superseded by NNNN`. Never delete an ADR. Never write the rule of today into an old ADR: its row has it. An old ADR gets only one dated line, with the owner's words, when a PR comment changed the decision.
- Action items (not first time): keep grill's items; refine them and add the technical ones, in dependency order, same format: `- [ ] T-n: <short name>: <what it adds, in plain words> so <why> | done: <what the user can see, run or check> (folders: a/, b/) (after: T-a | none)`. Put a blank line between two item lines. One PR per feature, end to end (plan-rules.md): store a field and return it in one item, not two; split only past the size limit. Two items that finish one feature -> merge them. Every detail traces to plan.md, the brain dumps or this conversation, except a marked pick; anything else you don't know, ask.
  - The project skeleton (package, test runner, one integration test in `tests/integration/` that starts the app, CI passing) is the first action item of the first chunk that writes code.
  - A decision chunk also ends in PRs: its action items write the choice into the repo (config, data or code).
- Waves: give each item an `after:` mark (rule in plan-rules.md, `Item order and waves`). Name only earlier items. An item needs another item when it calls, reads or changes what that item adds (a function, a table, a field, a file), or when both change the same function or the same migration chain. Not sure -> read the code or ask. Still not sure -> name it: a wrong `none` gives two PRs that break main together. The architecture page item is `after:` every other item of the chunk. Items in another repo get `(repo: <name>)`.
  - Check late work and each `after:` mark against plan-rules.md, `Versions`. Late work in an early chunk -> move its item to a chunk of a later version, and tell the user. A mark on an item of a later version -> remove it (`Versions`, rule 5: keep the real needs) or split the item.
  - Plan for parallel work: aim for wide waves. An `after:` mark is only for a real need of the rule above. Never add one only because two items change the same file.
  - Two items that do not need each other change the same file -> give each feature its own file in the Layout (for example `jobs.py` and `ideas.py`, not one `db.py` for all). An existing shared file blocks several items -> propose a small item that splits it, first in the chunk. shipit builds two items at the same time only when they change different files (READMEs do not count).
  - Most waves have one item -> tell the user which marks cause it, and what would make the waves wider.
- Waves page: draw the waves before the user confirms them.
  1. Write notes for the user to `$(git rev-parse --git-common-dir)/waves-notes.md`, in plain words. Say what each wave builds and why; the longest chain of tasks; each fake that a later task replaces; each "Check these" warning and what to do about it. `## ` starts a heading and `- ` a list item.
  2. From the repo root, run `python3 <this skill's dir>/../shipit/waves_html.py --notes <that file>`. It writes `docs/waves.html`: one column per wave, one row per chunk.
  3. Show the waves in one line (for example "wave 1: T-10; wave 2: T-11, T-12"). Tell the user to open the page (`open docs/waves.html`). Ask them to confirm.
- Architecture page: set the chunk's `Architecture page:` line (rule in plan-rules.md). Propose `rework` or `skip: <why>` from the action items; the user confirms. Rework -> last action item `- [ ] T-n: Architecture page and diagram for chunk N (folders: docs/architecture/)`; keep it last. Skip -> no page item; remove one if present. In both cases, each item that changes the architecture updates an existing page in its own PR (`rules/files/page-update.md` of the plugin); the last item then checks the whole page. A `T-n` scope that makes a larger change gets `- [ ] T-m: Architecture page and diagram for T-n (folders: docs/architecture/)` right after T-n.
- Questions: answered ones leave the chunk (the answer lives in a decision, the description or an action item).
- Layout decided -> repo-root `AGENTS.md` `## Layout` (create if missing): one line per top-level folder: what it owns. Each folder's `README.md` is written by the action item that creates the folder.
- Not first time: update the description if the conversation changed what happens; tick `- [x] Architecture session`.
