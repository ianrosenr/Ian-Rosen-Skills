---
name: quick
description: 'Quick flow for small tools. One conversation settles only architecture and logistics, plus a fixed security and cost check. Then fresh headless sessions build the whole tool, test it end to end, check it, write an architecture page, and open one PR. The PR merges by itself when the check is clean, the page is complete and no security or cost item applies. args: "[what the tool does]"'
model: opus
disable-model-invocation: true
metadata:
  version: "1.7.0"
---

# quick

The slim version of the build flow. Use it for tools where the owner does not care how the code looks inside. The owner answers architecture and logistics questions once. Fresh sessions do the rest. Security and cost are the only things the owner must always see.

Compared to the full flow: no plan.md, no chunks, no ADRs, no IMPLEMENTME.md, no issue, one PR per tool, auto-merge. The architecture page (`docs/architecture/index.html` and its diagram, no video) is written once, at the end of the build.

## Writing (ASD-STE100)
Write every output in ASD-STE100 Simplified Technical English: chat, reports and every file you write. Use short sentences: 20 words max for an instruction, 25 for a description. Write one instruction per sentence, in the active voice and simple tenses. Use one word for one meaning and simple, common words. Do not use idioms or filler. Do not change code, paths, frontmatter, quoted user words, or a template's required headings and line formats.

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
Run one Bash call: `git rev-parse --show-toplevel; gh repo view --json nameWithOwner -q .nameWithOwner; git status --porcelain; ls plan.md docs/quick 2>/dev/null; ls "$(git rev-parse --git-common-dir)/quick" 2>/dev/null; command -v d2 || echo "d2: missing"; true`.
- Not a git repo, or no GitHub repo -> stop. Reply: "Make the repo first: run `nr new` in your terminal. Then open the new repo and run `/irs:quick` there."
- The repo has a `plan.md` -> stop. Reply: "This app has a plan. Run `/irs:grill <feature>` here, so the feature gets its decisions and its place in the plan."
- A run dir `.git/quick/<slug>/result.json` has `"state": "andon"` -> go to **Resume**.
- `d2: missing` -> tell the owner: "Run `brew install d2` before the build. The architecture page needs it to draw the diagram." D2 is a tool that turns a text file into a diagram.

## Talk
1. Brain dump. Ask only: "Tell me what the tool should do: what goes in, what comes out, who uses it, where it runs. Any order, any length." Stop and wait. Skip this step when the args already say it.
2. Questions. Ask only architecture and logistics. Ask one question at a time, with 2-4 options and your recommendation first. Skip what the dump answered. Usually 3-6 questions. Cover:
   - Language and runtime. Default: Python 3.12+, uv, pytest.
   - How it starts: a command, a schedule, a web page, a bot.
   - Where it runs: laptop, homelab, GitHub Actions, other.
   - Input and output: files, an API, a web form, the terminal.
   - Storage: none, files, SQLite, other.
   - Outside services it calls.
   - End-to-end check: one command a user runs, and what they must see.
3. Do not ask about code structure, names, libraries or test layout. Pick the simplest option yourself and write it under Decisions.
4. Stop list. For each item that the tool touches, ask one direct question: what, where it comes from, and the limit (for example a spend cap).
   - Secrets or auth for an outside service or tool: recommend a login that is not a static API key or personal access token (OAuth, OIDC or workload identity, or the service's own CLI or app login) first, whatever the setup work (owner rule). Offer a static API key or personal access token only when the service has no other login. Write the login method on the spec's `secrets` line. Then show the full list in one message: each item `no` or `yes: <what>`. Ask the owner to confirm it.
   - Each `yes` that the owner confirms is approved. An approved item does not stop the merge.
   - Set `automerge: yes`. Tell the owner: "The PR merges by itself when the check is clean, CI passes, the architecture page is complete and the code has no stop list item beyond this list. Else it waits for you."
   - Set `automerge: no` only when the owner asks to read the PR before it merges.
5. Spec. Pick a short slug (`[a-z0-9-]`). Write `docs/quick/<slug>.md` from `spec-template.md` in this skill's directory. Write only what the owner said or picked, plus your Decisions. Leave it uncommitted.
6. Show the spec path and a 5-line summary. Ask: "Build it?" Change the spec on any edit request, then ask again.

## Build
On yes:
1. Tell the owner: "Do not edit files in this folder until the build ends. The build uses this folder."
2. Run `python3 <this skill's dir>/quick.py docs/quick/<slug>.md` with Bash `run_in_background`. A build can take 30 minutes. Do not poll. Wait for the notification.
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
- Architecture page: the `page` value from the JSON. Written -> "Open it: `open docs/architecture/index.html`." A page that is not written or is incomplete blocks the merge: the PR waits for the owner.
- Total cost of the headless sessions (sum of `usd`).
- Next:
  - merged: "Run `git checkout main && git pull` to use it."
  - PR waits for you: "Read the PR, then merge it on GitHub." Add the reason (unapproved stop list item, check not clean, CI failed, architecture page not complete, or `automerge: no`).
  - stopped: "Answer the questions: run `/irs:quick` in this repo."
  - failed: the error and the run dir path.
