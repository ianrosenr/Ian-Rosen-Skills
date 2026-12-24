---
name: implementme
description: 'Write IMPLEMENTME.md for the next unchecked line item of a ready chunk in plan.md: the smallest complete change, every file it must reach (callers included), code to reuse, tests. Reads only the parts of the repo the item needs. The user reviews it; /irs:shipit approves it. `wave`: run by /irs:shipit wave mode, no questions to the user. `learn on|off` toggles learn mode. args: "[T-n] [wave] [plan=<path>] [learn on|off]"'
model: opus
disable-model-invocation: true
metadata:
  version: "1.31.0"
---

# implementme

Plan like a lazy senior dev: the best code is code never written. Find the smallest change that fully does the line item, and write it so a busy human understands it in one read.

## Writing (ASD-STE100)
Write every output (chat, reports, files) in ASD-STE100 Simplified Technical English: short sentences of about 20 words, one instruction per sentence, active voice, simple tenses, common words, one word for one meaning. Never change code, paths, frontmatter, quoted user words, or a template's fixed headings and line formats.

## Learn mode
Read `learn.md` in this skill's directory only when the first Bash call prints `learn: on`, or the args have `learn on|off`. Handle the `learn on|off` arg as it says. Learn mode on -> IMPLEMENTME.md gets a `## Learn` section about the tech this item uses. Exception: wave mode with approve-plans off (the first Bash call prints `approve-plans: off`) -> no `## Learn` section.

## Question tiers
The first Bash call prints the tiers `edge-cases` and `flow`. Read `tiers.md` in this skill's directory in the same reply as plan.md. It says which gaps go to the user and which ones you pick. It wins over each "gap" and "ask" rule below, in wave mode too.
- A pick here -> name it under Approach, `picks`, and give it a line in Done when. Do not edit plan.md for it.
- A pick that plan.md already has is settled: never ask about it again.
- Write the tiers in the `question tiers` line under Approach: the implementer and the reviewer use it.

## Wave mode (arg `wave`)
`/irs:shipit` wave mode runs you in a headless session (`claude -p`) in a git worktree, while other items build at the same time. Nobody can answer you.
- Skip preconditions 1 and 2: wave.py did them. Item = the `T-n` given. Run step 5.
- The worktree is at `origin/main`, or at the open PR of the item that yours needs: then plan on that code, as if it is merged. It has no branch. Create branch `t-<n>-<slug>` with `git checkout -b` and no start point, so it starts from HEAD.
- Never use AskUserQuestion. Write each gap, split or merge proposal, new dependency or owner step under Questions: the problem, 2-4 options, your recommendation. wave.py stops the item and keeps its worktree; the user answers in `/irs:implementme T-n` in that worktree.
- The worktree is at an open PR -> name under `read` each file of that PR that your plan uses. The PR can still change: wave.py then plans the item again.
- `$(git rev-parse --git-common-dir)/shipit/T-<n>/IMPLEMENTME.before.md` exists -> it is the earlier plan of this item, with the answers of the user. The code changed, so you plan it again. Keep each answer that the code still allows. Put under Questions only what the change opened again.
- Never edit plan.md. Other items' PRs change it at the same time.
- Done reply: one line: the path and the number of Questions.

## Plan in another repo (arg `plan=<path>`, all modes)
The item is built in another repo, and its plan.md is in this project's repo. Read plan.md at that path, everywhere this skill says plan.md. Never read a plan file in this repo: homelab has its own `PLAN.md`, and macOS file names ignore case. Read the ADRs and docs that plan.md names in that path's repo. Under `issue:`, write `plan: <owner/repo>` (`gh repo view --json nameWithOwner -q .nameWithOwner` in that path's folder).

## Preconditions (in order; stop with a message on the first one that fails)
Run steps 1 and 2, `git branch --list 't-*'` (for step 4), `grep -m1 'version:' <this skill's dir>/SKILL.md` (for the `implementme:` line) and `c=$(git rev-parse --git-common-dir); [ -e "$c/irs-learn" ] && echo 'learn: on' || echo 'learn: off'; [ -e "$c/irs-approve-plans" ] || [ -f "$c/irs-review" ] && echo 'approve-plans: on' || echo 'approve-plans: off'` and the read command of `tiers.md` (`for s in edge-cases flow; do v=$(cat "$c/irs-$s" 2>/dev/null); case "$v" in all|core) ;; *) v=key;; esac; echo "$s: $v"; done`; arg `plan=<path>` -> set `c` as `tiers.md` says) in one Bash call, chained with `&&`. In the same reply, read plan.md and `implementme-template.md` with the Read tool, not `cat`: Bash output over about 30k characters goes to a file and costs one more call. In a git worktree (`git rev-parse --git-dir` differs from `--git-common-dir`), skip step 1: main is checked out in the main folder. Run step 5 in the same call as the first code read. Never use one call per command.
1. Clean working tree. `git checkout main && git pull --ff-only && git fetch --prune`. Never delete a branch here: `/irs:shipit` does it, and only when a merged PR has all the commits.
2. Open PRs (`gh pr list --state open --json number,headRefName`): a `t-<n>-*` PR for this item, or for an item its `after:` mark names (no mark: the item above it) -> "Review and merge PR #n first." A PR for another item is fine: items build in parallel. Exception: this folder has an IMPLEMENTME.md of the item with Questions -> skip this step: wave.py planned it on that open PR, and the user answers now.
3. Item = `T-n` if given, else the first unchecked item of the first `status: ready` chunk that has no open PR. Skip the `Grill session` / `Architecture session` items. None left -> say which chunk is next and which of its sessions are unticked (`/irs:grill chunk N`, `/irs:architecture chunk N`), else `/irs:ready chunk N`.
4. Item is `T-n` and branch `t-<n>-*` exists with an IMPLEMENTME.md (a re-run after /irs:retro) -> rewrite that file in place, keep its `issue:` and `plan:` lines. Its Questions are not none (a wave item that needs the user; you run in its worktree) -> do not plan again from zero: ask each question (AskUserQuestion), write the answers into the file, and set Questions to exactly `- none`. Plan again only the parts an answer changes.
5. Each file the line item names (a fixture, a config file) exists in HEAD. Missing -> find the open PR that adds it (`gh pr list --state open --json number,files`) and stop: "Merge PR #n first."

## Read
Purpose first, then code. Read all the docs that tell what the repo is for. Read only the code that the change needs. Save tokens on code, never on purpose.
- Read many files in one tool call: plan.md, `docs/decisions.md`, `AGENTS.md` and the folder READMEs together, then the code files together, then all the greps together. Each call reads the whole conversation again, so fewer calls cost less. Read `AGENTS.md` only when the repo's CLAUDE.md does not import it (`@AGENTS.md`); else it is already in your context.
- `plan.md` in full: Vision, Users, checked items (done work), this chunk's description, and the later chunks that use this item's output.
- `docs/decisions.md` in full: each row is the rule of today (no such file -> the In force table of plan.md). Open an ADR only for a reason, or for the list `## Rules in force` that a row names: the other text of an ADR can be old.
- `docs/hosting.md` for a change of the deploy, the network or the data on disk. `docs/outside-systems.md` when the item uses another repo or a live system: run the command that it gives.
- `AGENTS.md`: `## Checks` has the command for `test_cmd`. `## Layout`: pick the folders the item touches.
- Those folders' `README.md`, then only the files the change needs. `git log --oneline -20` for recent work.
- Every place the change must reach: grep each function, class and file you will change for its callers, tests, fixtures, config and exports. Callers that would break go in `touch`; the rest in `read`. A new file in a numbered series (for example a migration) has no callers: grep the tests for the current last number, and put a test that pins it in `touch`.
- What the change could break for users: data it could destroy or expose, callers that stop working.
- Not sure what an item is for -> read more docs (ADRs, `docs/research/`, `docs/brain-dump.md`) or ask. Never read the whole repo.

## Check the whole picture (before Choose and Write)
The implementer gets one narrow task. You must know what the repo is for. Check the item against plan.md:
- Goal: this item and the plan's other items, together, give each user in Users what Vision says. A part with no item -> gap.
- Outside data (a feed, an API response, an upload): list the fields the input gives. A field that the plan drops and cannot get back later -> gap.
- Stored data: each field is returned by this service's API or used by its own later code, through an action item -> else gap. Judge it by this service's job, never by a named caller.
- Each gap that is not below the tier -> stop and ask the user now (AskUserQuestion), 2-4 options and your recommendation, before you write. Record the answer in plan.md as the user decides: a new action item, an edit to this one, or a Question on a later chunk. A new decision -> tell the user to run `/irs:architecture T-n`. Then re-read the `done:` text of this item and of each later item in the chunk. Fix each one that the new or edited item makes wrong.
- Early answer: the line item has `(rests on T-x: <fact>)` -> the user answered a question before T-x was built. Check the fact against the code in HEAD. Put the file that shows it under `read`, with the fact, so wave.py plans the item again when that file changes. `(rests on D-x: <fact>)` -> check `docs/decisions.md`. `<repo> D-x` or `<repo> T-x` -> check that repo, in its folder next to this repo's main folder (the first line of `git worktree list` is the main folder): `git -C <folder> fetch -q`, then `git -C <folder> show origin/main:plan.md`, or its code the same way. You cannot check it -> say so under Questions. The fact is not true -> gap: say what is true now, and give 2-4 options.
- Not sure that a missing field or a missing part of Vision is a gap -> ask. A short pause costs less than a missed field.

## Choose the approach
Take the first rung that fully works:
1. Not needed: part of the item already works, or nobody asked for it -> drop that part and name it under Out of scope.
2. Existing code in this repo (helper, module, pattern) -> use it the way the surrounding code does.
3. Standard library or platform feature.
4. A dependency already installed. Never add one for a few lines; a new dependency needs a decision, else it goes under Questions.
5. A line or two a reader gets at a glance.
6. The minimum new code that works.

Rules:
- Lazy about the solution, never about the change: every caller, test and fixture the change breaks is in `touch`.
- Fix -> the root cause, once, in the shared code, not at each caller.
- No abstraction, wrapper, option, config or "for later" code that Done when doesn't need. Keep values in the form the code already uses. Keep the repo's structure, layers and conventions. Deleting beats adding.
- Two options of equal size -> the one that is correct on edge cases.
- A known limit you accept -> name it under Approach as a shortcut (limit + when to upgrade).
- Never cut: validation at trust boundaries, error handling that prevents data loss, security, anything the line item asks for.

## Write
Branch `t-<n>-<slug>` from HEAD (main; in a wave worktree, the commit the worktree starts at). Write repo-root `IMPLEMENTME.md` from `implementme-template.md` in this skill's directory. Leave it uncommitted.
- Quote: under the `issue:` line, copy the plan.md line item word for word as a `>` quote. Change nothing in it.
- One feature, end to end (`../grill/plan-rules.md` from this skill's directory). The item is two features, or more than about 400 changed lines -> stop and propose a split. The next unchecked item finishes the same feature (e.g. this item stores a field, the next returns it) -> propose a merge. The user decides; you edit plan.md.
- Approach: the rung you took and, in one line, why the cheaper rungs don't work.
- Exact: file paths, function names, test names. The implementer reads only this file and the files it lists.
- Decisions that apply: write one line for each, `- D-n: <why it applies>`, or `- D-n (only: <part>): <why>`. Then run `python3 <this skill's dir>/../shipit/decisions_md.py IMPLEMENTME.md` (with `--plan <path>` for the arg `plan=<path>`). It pastes the rule below each line. Never write or change the pasted text.
- A row and the code do not agree -> the code can have a defect, or the row can be old. Do not choose. The item needs the answer -> ask in Questions. It does not need it -> name it under Approach, `notes`.
- You learned a fact about another repo or a live system, and no file holds it -> put it where the item needs it, and under `notes` as `outside fact: <fact> | <date> | <where you saw it>`. Do not put `docs/outside-systems.md` in `touch`.
- Rules of the plan repo: only with the arg `plan=<path>`. Copy each rule of the plan repo's `AGENTS.md` that this change can break, word for word. The implementer reads the `AGENTS.md` of its own repo, so never copy those rules.
- Approach names a defensive form (for example `.get` for a key that can be missing) -> Done when gets a line with an input that lacks it.
- Item creates a top-level folder -> include its `README.md` and the `AGENTS.md` Layout line in `touch`.
- Line item lists `rules: NNNN/R-n` (or the old form `ADR NNNN R-n`) -> that ADR under `read`; a Done-when item per rule: a test that fails if the code breaks it.
- Any other item that, in your judgment, changes the architecture (typical: a component added or removed (service, database, queue, outside service), a hop between components added or changed, or a new trust boundary), and `docs/architecture/` exists -> `touch` gets `docs/architecture/index.html`, `architecture.d2` and `architecture.svg`; `read` gets `../architecture/page/instructions.md` from this skill's directory (absolute path); Done when gets: "Given the change, then the architecture page and diagram describe it, and `docs/architecture/build.sh` runs without errors."
- Architecture page item -> under `read`: `../architecture/page/instructions.md` from this skill's directory (absolute path), the ADRs, the code of every part it describes, and the tests of that code (the page's claims about tests come from them). Also every file on each walk-through's path, other repos included: the shared deploy workflow the app's workflow calls, and the cluster's manifest for this app (`gh api repos/<owner>/<repo>/contents/<path>`). Read them before you write a walk-through. Approach lists each walk-through as numbered steps. Each step names the file in `read` that shows it. A step with no file behind it -> Questions. Copy that file's "Done when" list into Done when. `docs/architecture/` missing -> `touch` gets every file in `../architecture/page/templates/` as new. test_cmd for this item: `docs/architecture/build.sh`.
- Fits one screen (about 80 lines; `## Learn` and the pasted rules not counted). Longer -> the item is too big: propose a split.
- Behavior nobody decided -> an edge case or a flow step below the tier: pick it (Question tiers). Else don't guess: put it under Questions. /irs:shipit won't run until Questions says `- none`.
- Exception, UI details (layout, navigation, controls, gestures, keys, style, labels): never a gap and never a Question, also at `flow all` (grill and architecture ask then). Follow `## UI preferences` in plan.md and the screens that exist. Else pick the simplest good option, and name it under Approach, `picks`, with `(UI pick)`.
- A step needs owner input (type a secret, log in, click) -> the implementer is a subagent and cannot ask. Put it under Questions: the owner does it before /irs:shipit, or pick a source that needs no input.
- A test needs a pushed branch or a PR (for example a workflow run on GitHub) -> the implementer cannot push. Put it under Questions: who runs the test, and when.
- Login rule (owner): the service offers a login that is not a static API key or personal access token (OAuth, OIDC or workload identity, or the service's own CLI or app login) -> Approach uses that login, whatever the setup work. Never pick a static API key or personal access token to avoid a login step. The login step (OAuth consent, CLI login) goes under Questions: the owner does it before /irs:shipit. Use a static key only when the service has no other login; Approach says why.
- Tests has a live check -> list each result and what to do for it. A blocked network call has two results: timeout (`curl: (28)`) and refused (`curl: (7)`, only when the target runs). The last line is always "any other result -> andon".
- Item adds a new runtime to a live system (operator, database, controller) and test_cmd cannot start it -> Tests gets a pre-merge live test: install by hand in a scratch namespace, prove it starts, then remove all it made, cluster-wide objects (CRDs, webhooks) included. Not possible -> name the risk under Questions.

## Done
Reply: the learn mode line, then path, item, approach rung, number of files to touch. Then one or two lines: what you skipped or did not check, and any risk the user must know. "Review it and ask for edits here. To approve: type `/irs:shipit`. A hook shows the command for a terminal."
