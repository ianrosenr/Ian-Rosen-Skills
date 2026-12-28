---
name: ready
description: 'Check one chunk of plan.md for obvious gaps (sessions not done, questions left, security, data loss, a safeguard that comes too early, action items that split one feature or pass the size limit), then on the user''s yes mark it ready, open a plan PR and merge it. The items of the chunk build after that merge. args: "[chunk N] [edge-cases all|key|core] [flow all|key|core]"'
model: opus
disable-model-invocation: true
metadata:
  version: "2.25.0"
---

# ready

Input: repo-root `plan.md`. Chunk = `chunk N`, else the first chunk with `status: draft`.

## Writing (ASD-STE100)
Write every output in ASD-STE100 Simplified Technical English: chat, reports and every file you write. Use short sentences: 20 words max for an instruction, 25 for a description. Write one instruction per sentence, in the active voice and simple tenses. Use one word for one meaning and simple, common words. Do not use idioms or filler. Do not change code, paths, frontmatter, quoted user words, or a template's required headings and line formats.


## Start
1. Bring local main up to date before the checks. The sessions' plan edits are not committed yet, so keep them: `git checkout main && git fetch && git merge --ff-only --autostash origin/main`.
2. The command fails, or `git diff --name-only --diff-filter=U` prints a file -> stop. Show the error or the files that conflict. Do not fix them. With a conflict, the edits are also in `git stash list`.
3. `git branch --list 'plan-chunk-*'` names another chunk that plan.md shows as `draft` -> stop: "Merge the plan PR of chunk N first."
Why: a PR merged on GitHub (for example "Plan: chunk 6 done") left local main 1 commit behind. The plan branch would start from an old main.

## Question tiers
Read `../implementme/tiers.md` from this skill's directory at the start of each session, and run its command. A gap below the tier is never a blocker: pick it (section Picks) and continue. Handle the args `edge-cases <tier>` and `flow <tier>` as it says. The final reply has its status line.

## Checks (obvious gaps only)
Read `../grill/plan-rules.md` (the form of chunks and items, and the versions) and `docs/decisions.md` first. An old plan, as its part `Old plan` says -> follow that part before the checks.
1. `- [x] Grill session` and `- [x] Architecture session` are both ticked. Else stop: run those sessions first.
2. The chunk's Questions list is empty. Turn each one below the tier into a pick. Each one left is a blocker.
3. Security and money: untrusted input, auth, secrets, PII, a payment or a possible bill touched by an action item with no decision.
4. Data: an action item can lose or corrupt user data with no decision. Exception: a loss that only the missing backup causes is no blocker when a decision shows that the user accepted that risk. An item that can itself delete or corrupt data still needs its own decision.
5. Chunk size: 2-10 action items (owner tasks not counted). One item -> propose a merge into a related chunk of the same version next to it (not a decision chunk or a new-repo chunk). More than 10, or a plan commit the user cannot review in about one hour (count the decisions and ADRs) -> propose a split. Action items: each is one feature end to end and under the size limit (plan-rules.md); two items that finish one feature -> propose a merge. Ordered so each builds on earlier ones, together they do what the chunk's description says (anything missing?).
6. Decisions conflict with each other or with Non-goals.
7. The chunk has an `Architecture page:` line. `rework` -> the last action item is `Architecture page and diagram for chunk N`. `skip: <why>` -> no page item, and no item adds or removes a component, adds or changes a hop, or adds a trust boundary (else propose rework). Every action item marked `(needs: architecture)` has had its `/irs:architecture T-n`.
8. Project files: run `python3 <this skill's dir>/../shipit/truth.py` from the repo root. Each `block:` line is a blocker: correct it yourself when the line says how. Read each `warn:` line, and correct a line that is false. Then read each row that this chunk added or changed next to its ADR. A rule, limit or exception of the ADR is not in the row -> blocker.
9. Stored data is output: each ADR in this chunk has an `exposed by:` line, and each T-n it names exists in plan.md. An action item stores data that this service's API does not return and its own code does not use -> blocker.

10. Waves: each `after:` mark names only earlier items that exist in plan.md (so no loops). Two items with no `after:` link between them that change the same function, table or migration chain -> blocker. Item lines of the chunk have a blank line between them; missing -> add it (format only, not a blocker). A chunk with 2 or more items and no `after:` mark -> tell the user all items build one at a time, and offer `/irs:architecture chunk N` to add marks (not a blocker).
11. Owner decisions that would stop a planning session later. Read each open action item and look for two kinds only. (a) Its new behavior meets an existing rule (pause, block, retry, restart, limit), and no decision or pick says what happens. Below the tier -> pick it. (b) It names an outside thing (a repo, an account, a field of an API), and nobody checked that it exists: check it now if you can. Each one that is left is a blocker. Why: all 6 questions that stopped an item in 40 planning sessions were gaps in the plan, not in code that did not exist yet. Asked here, they stop no build.
12. Early answers: run `python3 <this skill's dir>/../shipit/ahead.py --chunk N` from the repo root. Each line under `Problems` is a blocker. A line says that an item is merged -> read the code now. The fact is true -> remove the mark `(rests on T-x: ...)` and continue. The fact is not true -> ask the question again, with what the code does.

13. Old notes of the builds: run `grep -hE "false text:|outside fact:" "$(git rev-parse --git-common-dir)"/shipit/T-*/report.md "$(git rev-parse --git-common-dir)"/shipit/T-*/IMPLEMENTME.md "$(git rev-parse --git-common-dir)"/shipit/T-*/plan-notes.json | sort -u`. A false text whose exact words are still in the file -> check it, and correct it in this plan commit (a code comment: propose an item). An outside fact that no file holds -> add it to `docs/outside-systems.md`. Not a blocker.
14. Versions (plan-rules.md, `Versions`). Each of these is a blocker. In a plan with the line `Versions: none`, check only the order of access security (rule 4).
   - Late work is in version 1 or in a core version, and no decision moves it earlier. Propose the later chunk that it goes to.
   - An item waits for an item of a later version, or for late work that must move. Propose to remove the mark (`Versions`, rule 5: keep the real needs) or to split the item.
   - A part that is not built breaks the order of access security (`Versions`, rule 4). For a built part, follow that rule: it alone is no blocker. Never propose to move access security later.
   Late work moves and no decision accepts the risk of a loss -> ask that question here, once. Write the answer as `/irs:architecture` does (section Write, "Decisions").

Not blockers: naming, UI details (layout, controls, gestures, style, labels: Claude picks them), details the implementme step can settle from the code, edge cases and flow below the tier (pick them).

## Rules
- Never answer a question that the tier gives to the user, and never edit decisions. Exception: add the decision with the answer about the risk in check 14. Then correct each decision row that this answer makes false, as `/irs:architecture` does (section Write, "Decisions"). Propose splits and merges; the user decides.
- Each blocker: where (T-n, D-n or E-n), problem, a question for the user with 2-3 options.

## Done
- Block -> list blockers. Next: answer them (in this chat for small ones, or `/irs:architecture chunk N` / `/irs:grill chunk N`), then `/irs:ready chunk N` again.
- Pass -> redraw the waves page as `/irs:architecture` does (section Write, "Waves page", steps 1-2), so it shows the plan as it is now. Tell the user to open it (`open docs/waves.html`). List each `(edge pick)` and `(flow pick)` of the chunk in one line: the yes also approves them. Then ask "Mark chunk N ready and merge its plan PR?" AGENTS.md or CLAUDE.md changed -> name it in the question: the yes is its only review. On yes: set `status: ready`; set `status: done` on each `status: ready` chunk whose action items are all checked; shorten each done chunk (below); create branch `plan-chunk-N` from main; commit plan.md, `docs/` (each file that the sessions changed), AGENTS.md and CLAUDE.md (if changed) and each other file the chunk's sessions added (with its folder's README.md line; no line -> add it) as `Plan: chunk N ready`; `git checkout main`. Then push it and open the plan PR: `git push -u origin plan-chunk-N && gh pr create --head plan-chunk-N --title "Plan: chunk N ready" --body "<the decisions and the action items, one line each>"`. Why a PR: all items of the chunk can then start at the same time. Then merge it: `python3 <this skill's dir>/../shipit/plan_pr.py N`. It waits for the checks. It merges only when each file is plan text (plan.md, `docs/`, a README.md, the root AGENTS.md or CLAUDE.md) and the checks pass. The yes is the review, so the user never merges a plan PR (owner: "I dont every want to have to merge plan prs myself"). `plan PR: merged` -> `git fetch && git merge --ff-only --autostash origin/main`. `plan PR: not merged: <why>` -> tell the user why; the user merges it. Never use `--admin`. Reply with the PR link and the result. Next: `/clear` and `/irs:shipit`. An `/irs:shipit` run that already goes starts the items by itself. If shipit opened this window: the user types `/exit`. Then `/irs:shipit` starts in a second terminal and builds each item that can start, and the session for the next chunk starts here. Say this in the question too: the yes also starts the build. This yes approves the items. The plan PR must be merged before a grill, architecture or ready session for another chunk: two plan branches change the same parts of plan.md. After that merge, such a session can run while shipit builds. More than one chunk can be ready. Add: for more control over each item's implementation plan, turn on plan approval with `/irs:shipit approve-plans on`. Then each IMPLEMENTME.md waits for the user before it builds.
- Shorten a done chunk: each chunk with `status: done` that still has full item lines keeps only its header, its description and one line per action item: `- [x] T-n: <short name>`, with its marks `(repo: ...)` and `(pr: ...)`. Shorten a chunk only when its chunk report exists (`$(git rev-parse --git-common-dir)/shipit/chunk-<N>.md`). No report yet -> leave the chunk as it is: the report comes at the end of the `/irs:shipit` run, and a later /irs:ready shortens the chunk. Delete the rest of each item line, the two session items, the `Architecture page:` line and the Questions list. Never change the description, a `T-n` id, or a chunk that is not done. The full text stays in git history and in the chunk report. Why: /irs:implementme reads plan.md in full for each item; the code shows how a done item works.
