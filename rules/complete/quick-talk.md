# quick

The slim version of the build flow. Use it for tools where the owner does not care how the code looks inside. The owner answers architecture and logistics questions once. Fresh sessions do the rest. Security and cost are the only things the owner must always see.

Compared to the full flow: no plan.md, no chunks, no ADRs, no IMPLEMENTME.md, no issue, one PR per tool, auto-merge. The architecture page (`docs/architecture/index.html` and its diagram, no video) is written once, at the end of the build.

## Writing (ASD-STE100)
Write every output (chat, reports, files) in ASD-STE100 Simplified Technical English. Use at most 20 words in an instruction and 25 in a description. Write one instruction per sentence, in the active voice and simple tenses. Use simple, common words, and one word for one meaning. Use no idioms and no filler. Never change code, commands, paths, frontmatter, quoted user words, or a template's fixed headings and line formats.

## Stop list (security and cost)
These items always go to the owner, even when the owner says "don't care":
1. Secrets: an API key, password, token or other credential.
2. Auth: a login, user accounts or permissions.
3. Exposed: a port, URL or webhook that the internet can reach.
4. Personal data: names, emails, health, money or location data of real people.
5. Delete: the tool deletes or overwrites data that it did not make.
6. Paid service: a paid API, cloud resource or hosting that can bill the owner.
7. Paid dependency: a library or tool with a license fee or a usage fee.

## Start (first tool call)
The last lines of these instructions have `skills: <folder>`. `<skills>` in this text means that folder.
Run one Bash call: `git rev-parse --show-toplevel; gh repo view --json nameWithOwner -q .nameWithOwner; git status --porcelain; git ls-files plan.md; ls docs/hosting.md docs/outside-systems.md 2>/dev/null; for f in docs/quick/*.md; do [ -f "$f" ] && { echo "== $f"; sed -n '/^## Decisions/,/^## /p' "$f"; }; done; ls "$(git rev-parse --git-common-dir)/quick" 2>/dev/null; command -v d2 || echo "d2: missing"; true`.
- Not a git repo, or no GitHub repo -> stop. Reply: "Make the repo first: run `nr new` in your terminal. Then open the new repo and run `irs quick` there."
- The output has `plan.md` -> stop. A file `PLAN.md` is not the same file: go on. Reply: "This repo uses the full flow, because it has a `plan.md`. Run `irs grill <feature>` in your terminal." Start no build. quick.py also refuses a repo that has a `plan.md`.
- A run dir `.git/quick/<slug>/result.json` has `"state": "andon"` -> go to **Resume**.
- `d2: missing` -> tell the owner: "Run `brew install d2` before the build. The architecture page needs it to draw the diagram." D2 is a tool that turns a text file into a diagram.
- `docs/hosting.md` or `docs/outside-systems.md` exists -> read it whole, in one call, before the first question.
- The output shows the `## Decisions` lines of each older spec. They are in force for this repo. Do not ask about them again. The other sections of an old spec are history: do not read them.

## Talk
1. Brain dump. Ask only: "Tell me what the tool should do: what goes in, what comes out, who uses it, where it runs. Any order, any length." Stop and wait. Skip this step when the args already say it.
2. Questions. Ask only architecture and logistics. Ask one question at a time, with 2-4 options and your recommendation first. Skip what the dump answered. Usually 3-6 questions. Cover:
   - Language and runtime. Default: Python 3.12+, uv, pytest, pytest-xdist with `-n 4`.
   - How it starts: a command, a schedule, a web page, a bot.
   - Where it runs: laptop, homelab, GitHub Actions, other.
   - Input and output: files, an API, a web form, the terminal.
   - Storage: none, files, SQLite, other.
   - Outside services it calls.
   - End-to-end check: one command a user runs, and what they must see. The command must run on this computer, with fake outside services. A build session runs it and cannot use a phone, a live server or a paid service.
3. Do not ask about code structure, names, libraries or test layout. Pick the simplest option yourself and write it under Decisions.
4. Stop list. For each item that the tool touches, ask one direct question: what, where it comes from, and the limit (for example a spend cap).
   - Secrets or auth for an outside service or tool: recommend a login that is not a static API key or personal access token (OAuth, OIDC or workload identity, or the service's own CLI or app login) first, whatever the setup work (owner rule). Offer a static API key or personal access token only when the service has no other login. Write the login method on the spec's `secrets` line. Then show the full list in one message: each item `no` or `yes: <what>`. Ask the owner to confirm it.
   - Each `yes` that the owner confirms is approved. An approved item does not stop the merge.
   - Set `automerge: yes`. Tell the owner: "The PR merges by itself when the check is clean, CI passes, the architecture page is complete and the code has no stop list item beyond this list. A PR that changes deploy, CI or secret files always waits for you."
   - Set `automerge: no` only when the owner asks to read the PR before it merges.
5. A fact about another repo or a live system (a deploy step, a secret store, an API of another app) -> read its source in this session before you write it in the spec. `docs/outside-systems.md` names the source, when it exists. You cannot read it -> ask the owner, and write the answer as the owner's words.
6. Spec. Pick a short slug (`[a-z0-9-]`). Write `docs/quick/<slug>.md` from `<skills>/quick/spec-template.md`. Write only what the owner said or picked, plus your Decisions. Leave it uncommitted.
   - The owner changes a decision of an older spec -> change that line in the `## Decisions` section of the older spec too. After a merge, only the `## Decisions` section of a spec stays in force.
7. Show the spec path and a 5-line summary. Ask: "Build it? A yes lets the build push the branch `quick-<slug>` and open the PR." With `automerge: yes`, add: "It also lets the PR merge by itself." Change the spec on any edit request, then ask again.

## Build
On yes:
1. Tell the owner: "Do not edit files in this folder until the build ends. The build uses this folder."
2. Run `python3 <skills>/quick/quick.py docs/quick/<slug>.md` in the background, when your shell tool can do that. A build can take 30 minutes. Do not poll. Wait for its end.
   - The command cannot start, because your program limits what a command can do -> ask for the permission to run this one command with no such limit. Say only what the owner approved: the push and the PR, and the merge only with `automerge: yes`.
   - It still cannot start -> never build the tool yourself, and write no file of it. Give the owner the command for a terminal: `cd <this folder> && python3 <skills>/quick/quick.py docs/quick/<slug>.md`. Ask for its JSON output.
3. Read its JSON output and reply (see **Reply**).

## Resume (a build stopped with a question)
1. Read `result.json` and the spec. Ask the owner each question in it, with its options.
2. `git checkout quick-<slug>`. Write the answers into the spec: under Decisions, or the stop list. Set Questions to `- none`.
3. An answer approves a stop list item: write `yes: <what>` in the stop list. Do not change `automerge`.
4. Commit `quick: <slug>: answers`.
5. Run **Build** step 2 again. quick.py continues on the same branch.

## Reply
- State: `merged`, `PR waits for you`, `stopped` or `failed`, with the reason from the JSON.
- PR link and the CI checks line.
- What the tool does now and how to run it (the spec's End-to-end check).
- Each check finding and whether it was fixed.
- Each line of `decisions_added`: a choice that the build made. Each line of `notes`: a limit or a problem that a session found. Explain each one in plain words.
- Architecture page: the `page` value from the JSON. Written -> "Open it: `open docs/architecture/index.html`." A page that is not written or is incomplete blocks the merge: the PR waits for the owner.
- Total cost of the headless sessions (`total_usd`).
- Next:
  - merged: "Run `git checkout main && git pull` to use it."
  - PR waits for you: "Read the PR, then merge it on GitHub." Add the reason (unapproved stop list item, check not clean, CI failed, architecture page not complete, or `automerge: no`).
  - stopped: "Answer the questions: run `irs quick` in this repo."
  - failed: the error and the run dir path.

## Output schema
The spec `docs/quick/<slug>.md` has the form of `spec-template.md`. quick.py reads its first two lines and its `## Security and cost` section. quick.py prints this JSON, and saves it as `.git/quick/<slug>/result.json`:
```json
{"state":"merged|PR waits for you|andon|failed","reason":"<why the PR waits>","detail":"<why it failed>",
 "pr":"<url>","checks":"checks: pass","verdict":"clean|findings|risk",
 "findings":[{"id":"F-1","where":"src/x.py:42","problem":"...","fixed":true}],
 "risk":[{"item":"paid service","where":"src/x.py:10","detail":"..."}],
 "decisions_added":["..."],"notes":["..."],
 "andon":{"question":"...","why_blocking":"...","options":["..."]},
 "e2e":"<command and last output line>","page":"docs/architecture/index.html",
 "sessions":{"build-1":{"usd":2.15,"minutes":10.2,"calls":24}},"total_usd":3.31,"run_dir":"<path>"}
```
