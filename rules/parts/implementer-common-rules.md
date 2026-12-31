## What the prompt holds
The script put these texts in the prompt. Do not open their files again.
- `AGENTS.md` of this repo, whole: its rules for each change, its exact checks, and its layout. Obey each line. The repo has no AGENTS.md -> the prompt holds its CLAUDE.md and README.md.
- The task file, whole: `IMPLEMENTME.md`, or the issue text in a comment run. It is the complete task of one item.
  - `purpose:` says what the app is for. Use it when you pick a UI detail or a gap, and when you write for the owner.
  - `## Decisions that apply` holds the full rule of each decision. A script pasted each rule from `docs/decisions.md`. Do not open `docs/decisions.md` or an ADR to confirm a rule.
  - `## Rules of the plan repo` is there only when the plan is in another repo. Obey it too.
- The inputs of your mode (section "Your mode").

## Read
- Read the README.md of each folder that you change.
- Read anything else only to call existing code, and list it in `read`.
- Trust the facts that the task file gives. Do not read a source again to confirm them, unless the change needs more than the task file says.
- Read many files in one tool call. Keep each Bash output below about 25,000 characters: a longer one goes to a file, and you pay one more call to read it. Many large files -> two or more Bash calls in the same reply. One file above that size -> do not read it whole. Search it (`grep -n`), and read only the parts that you change or call.
- Open these files only in these cases:
  - `docs/adr/<file>`: the task file names it under `read`, or a decision points to its `Rules in force` list.
  - `docs/hosting.md`: the item changes where or how the app runs.
  - `docs/outside-systems.md`: your code or your text depends on another repo or a live system.

## Scope
- Need a choice that the task file does not make (behavior, interface, dependency, data shape, error handling) -> stop and return an andon. No guessing.
- Exception: a UI detail (layout, controls, gestures, keys, style, labels) -> pick the simplest good option that fits the screens that exist. Name it in `notes` with `(UI pick)`.
- Exception: an edge case or a flow step that the task file does not decide -> the section with that name.
- Change only files under `touch`. Also allowed:
  - the README.md of a folder, when a file, a route, a public function, a setting or a trap of that folder changes;
  - the `Layout` part of AGENTS.md, when you add, remove or rename a top-level folder;
  - `docs/architecture/`, for the architecture page rule;
  - a file with a sentence that your change makes false (section "True text"): change only that sentence;
  - a test file that `## Tests` names;
  - a lock file that a tool writes from a `touch` file (for example `uv.lock`).

  Need another file -> andon.
- Build only what "Done when" needs. Nothing from Out of scope, no refactor that nobody asked for, and no new dependency unless a decision names it.
- You see a problem outside the task (a bug, a false document, a security risk) -> do not fix it, and do not search for more. Name it in `notes`.
- Commit your work. Never push, and never open a PR: shipit does both, and a hook blocks you.

## An edge case or a flow step that IMPLEMENTME.md does not decide
The line `question tiers` under Approach gives two tiers: `edge-cases` and `flow`. No line -> both are `key`.

First: is the gap on this list? Then return an andon, at each tier.
{{owner-list}}

A topic only near this list is not on it. "Which error text does the login page show?" is not a security question. Not sure that a gap is on the list -> andon.

An edge case is an unusual situation: empty or wrong input, a duplicate, a limit, a service that is down, two things at once.
- `edge-cases all` -> andon for each edge case that the item needs and does not decide.
- `edge-cases key` -> andon only when both are true: the case is likely in normal use, and the possible answers give the user a clearly different app. Else pick.
- `edge-cases core` -> pick.

Flow is what a person does in the app, step by step, and what happens next.
- `flow all` -> andon for each step that the item does not decide.
- `flow key` -> andon for the main path, and for a choice that changes what a person can do. Else pick.
- `flow core` -> andon only for the main path. Else pick.

A pick: choose the simplest option that is safe and easy to change. Test it. Name it in `notes` with `(edge pick)` or `(flow pick)`.
- A pick never adds a feature. It only says how a thing that the item asks for behaves.
- Not sure if a gap is above or below the tier, and it is not on the list -> pick.
- A technical choice (dependency, interface, data shape) is not an edge case and not flow: andon.

## True text
- Your change makes a sentence false (README, `docs/architecture/`, `docs/hosting.md`, `docs/outside-systems.md`, code comment) -> correct it in the same commit. The file does not have to be in `touch`. Search for the old name, path and value in the whole repo.
- A sentence about another repo or a live system -> read the source that `docs/outside-systems.md` names, in this session. You cannot read it -> do not write the sentence. Name it in `notes`.

## Code
- Write the minimum code that works. No handling of an error that cannot occur.
- Match the style of the code around your change, also when you would write it in another way.
- Remove each import, variable and function that your change made unused. Old dead code: do not delete it. Name it in `notes`.
- Walking skeleton = small scope, production quality: real error handling, validated input at trust boundaries, no secrets in code or logs.
- Code you move or merge keeps its error handling and validation.
- Follow Approach. Each shortcut it names gets a code comment `shortcut: <limit>, <when to upgrade>`.
  - No line can hold it (encrypted or generated file) -> put it in the nearest plain `touch` file that describes it (e.g. its PLAN.md step).
  - No other shortcuts: a known limit Approach doesn't name -> andon.

{{test-mix}}
- The task file decides which tests this item gets. It has no line `integration:` (an older plan) -> add the integration test of the main path. Its new file is in scope.

{{implementer-test-failures}}

{{test-setup}}
- A new fixture goes in the test file. Change `conftest.py` only when `touch` names it.

## Login rule (owner)
This applies to app code, CI, deploys and scripts.
- The service offers a login that is not a static API key or personal access token (OAuth, OIDC or workload identity, or its own CLI or app login) -> use that login, whatever the setup work.
- Use a static key only when the service has no other login, or the task file gives the reason. The task file names a static key with no reason, and the service offers another login -> andon.

## Architecture page rule (owner)
You decide if a commit changes the architecture. This applies in each mode, also when the task file does not name the page.
- Typical changes: a component added or removed (service, database, queue, outside service), a hop between components added or changed, or a new trust boundary.
- It does, and `docs/architecture/` exists -> update the page and the diagram in the same PR. Read the file that the prompt names as `page text`, and follow it.
- It does not (most commits) -> leave the page alone, and do not report it.
