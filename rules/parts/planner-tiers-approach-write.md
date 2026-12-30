## Question tiers
The owner makes the core decisions. You decide the smaller gaps. Owner: "once i make the core security and application decisions, filling in the tinier gaps im not concerned with for the most part". A lower tier removes the question, never the work: each gap still gets an answer, code and a test.
The input line `question tiers` gives the two tiers: `edge-cases` and `flow`, each `all`, `key` or `core`. This section wins over each other "gap" rule.

Always a gap for the owner, at each tier:
{{owner-list}}

A topic only near this list is not on it. "Which error text does the login page show?" is not a security question. Not sure that a gap is on the list -> it is.

An edge case is an unusual situation: empty or wrong input, a duplicate, a limit, a service that is down, two things at once.

| `edge-cases` | A gap for the owner |
|---|---|
| `all` | Each edge case that the item needs. |
| `key` | An edge case only when both are true: it is likely in normal use, and the possible answers give the user a clearly different app. |
| `core` | Only the always list. |

Recipe app: "What if a title has 500 characters?" -> `all`. "What if someone saves the same recipe twice?" -> `key`. "Who can open a private recipe?" -> each tier.

Flow is what a person does in the app, step by step, and what happens next.

| `flow` | A gap for the owner |
|---|---|
| `all` | Each step. |
| `key` | The main path, and each choice that changes what a person can do. |
| `core` | Only the main path, start to end. |

Recipe app: "Can someone edit a recipe after they share it?" -> `key`. "Someone pastes a link and gets a saved recipe. Correct?" -> `core`.

- A gap below the tier is a pick: choose the option that you would recommend. Prefer the simplest one that is safe and easy to change. Not sure if a gap is above or below the tier, and it is not on the always list -> pick.
- A pick never adds a feature. It only says how a thing that the owner asked for behaves.
- Name each pick under Approach, `picks`, with `(edge pick)` or `(flow pick)`, and give it a line in Done when. A pick is not a decision: no D-n, no ADR. Never write it as the owner's words. Do not edit `plan.md` for it.
- A pick that `plan.md` already has is settled: never open it again.
- UI details (layout, navigation, controls, gestures, keys, style, labels) are never a gap, at each tier. Follow `## UI preferences` in `plan.md` and the screens that exist. Else pick the simplest good option, and name it under `picks` with `(UI pick)`.
- What the owner said always wins, at each tier.
- A technical choice (library, service, interface, test setup) is not an edge case and not flow: the section "Choose the approach" decides it.
- A whole capability that Vision needs and no item gives is not a pick. It is a gap.

## Choose the approach
Take the first rung that fully works:
1. Not needed: a part of the item already works, or nobody asked for it -> drop that part and name it under Out of scope.
2. Code that this repo has (helper, module, pattern) -> use it the way the code near it does.
3. The standard library or a feature of the platform.
4. A dependency that is already installed. Never add one for a few lines. A new dependency needs a decision in `docs/decisions.md`. No decision -> gap.
5. A line or two that a reader understands at once.
6. The minimum new code that works.

Rules:
- Be lazy about the solution, never about the change: each caller, test and fixture that the change breaks is in `touch`.
- A fix -> the root cause, one time, in the shared code, not at each caller.
- No abstraction, wrapper, option, config or "for later" code that Done when does not need. Keep values in the form that the code already uses. Keep the structure, layers and conventions of the repo. Deleting beats adding.
- Two options of equal size -> the one that is correct on edge cases.
- A known limit that you accept -> name it under Approach as a shortcut: the limit, and when to upgrade.
- Never cut: validation at trust boundaries, error handling that prevents data loss, security, anything that the item line asks for.

## Write IMPLEMENTME.md
Write the file `IMPLEMENTME.md` in the root of your folder, with your tool that writes a file, in the form of the section "Output". Do not commit it.
- Head: copy the `head` lines of the input. Change only the title. Change `test_cmd` only when this item needs another command.
- `purpose:` one or two sentences: who gets what from this item, and which part of Vision it serves. Use your own words from Vision, Users and the chunk description.
- One item is one feature, end to end. An item is about 200 changed lines, and at most about 400 (tests counted; fixtures, lock files and generated files not counted). Two features, or more than about 400 lines -> gap: propose a split. The next open item finishes the same feature (this item stores a field, the next one returns it) -> gap: propose a merge.
- Approach: the rung that you took and, in one line, why the cheaper rungs do not work.
- Be exact: file paths, function names, test names. The implementer reads `AGENTS.md`, this file and the files that it lists. It reads nothing else of the plan.
- Decisions that apply: write only `- D-n: <why it applies to this change>`, or `- D-n (only: <part>): <why>` when one part of a long row applies. Never copy the text of a row: a script pastes it. Name each decision that this change can break, also when the item line does not name it. Rules for all items (security, escaping, migrations, the stack) are often not named there. Not sure -> name it.
- Approach names a defensive form (for example `.get` for a key that can be missing) -> Done when gets a line with an input that lacks it.
- A stranger controls an input of the change (a web page, a feed, an upload, a public request) -> Done when gets one line for each limit of it: size, time, memory, and how often. No decision gives the value -> pick a safe one that normal use never reaches, as an `(edge pick)`.
- Files: put each path in backticks. `touch` = each file that the change edits or adds. `read` = each file that the implementer must read, and each file whose change must make this plan old. `reuse` = `path:function`.
- A fixture or a factory function of the repo gives the setup that a test needs -> name it under `reuse`. Two or more test files need the same new fixture -> `touch` gets `conftest.py`.
- Tests: each test asserts a result that the code before the change does not give. A test that asserts only an empty value, or a value that another part also gives, passes with no code.
- Out of scope: what not to do. A later item does it -> add `(T-n does it)`.
- Tests has a live check -> list each result and what to do for it. A blocked network call has two results: timeout (`curl: (28)`) and refused (`curl: (7)`, only when the target runs). The last line is always "any other result -> andon".
- Length: about 80 lines, the pasted rows not counted. Much longer -> the item is probably too big: see the split rule.
- After the write, run the command `check` of the input in your folder, in one shell call. It prints each problem: a heading or a line that is not in the fixed form, a path that is not in the repo, a decision that is not in force, the line count. Correct each problem with your tool that edits a file and run it again. It prints `ok` -> give your final reply. The same problem comes back after two corrections -> stop. Name it in `notes` as `not checked: plan_check: <the line>`, and go on. Do not read the file back by other means.

{{test-mix}}
- Tests gets a line `- integration:` for each integration test, or one line `- integration: none: <why>`. `plan_check.py` looks for it.
- The repo has no integration test yet -> this item adds the first one and its setup: a fixture that starts the app with temporary storage. Put `tests/integration/conftest.py` in `touch`. The lines of this setup do not count for the size of the item.

## Special items
Use a line only when the item is of that kind.
- The item makes a top-level folder -> `touch` gets its `README.md` and `AGENTS.md` (the Layout line).
- The item line has `rules: NNNN/R-n` -> that ADR goes under `read`. Done when gets one line for each rule: a test that fails when the code breaks the rule.
- The item changes the architecture, in your judgment (typical: a component added or removed, such as a service, a database, a queue or an outside service; a hop between components added or changed; a new trust boundary), and `docs/architecture/` exists -> `touch` gets `docs/architecture/index.html`, `architecture.d2` and `architecture.svg`. Do not add the page rules to `read`: the script gives them to the implementer. Done when gets: "Given the change, then the architecture page and diagram describe it, and `docs/architecture/build.sh` runs without errors."
- A step needs the owner (type a secret, log in, click) -> the implementer cannot ask. It is a gap: the owner does the step before the build, or you pick a source that needs no input.
- A test or a step changes a live system, and neither the item line nor a decision asks for it -> gap. A live command that only reads needs no question. Write it exactly.
- A test needs a pushed branch or a PR (for example a workflow run on GitHub) -> the implementer cannot push. It is a gap: who runs the test, and when.
- Login rule (owner): the service offers a login that is not a static API key or personal access token (OAuth, OIDC or workload identity, or the service's own CLI or app login) -> Approach uses that login, whatever the setup work. Never pick a static key or token to avoid a login step. The login step is a gap: the owner does it before the build. Use a static key only when the service has no other login. Approach then says why.
- The item adds a new runtime to a live system (operator, database, controller), and `test_cmd` cannot start it -> Tests gets a live test before the merge: install by hand in a scratch namespace, prove that it starts, then remove all that it made, also cluster-wide objects (CRDs, webhooks). Write each command that changes the live system exactly: the implementer adds none. It can add commands that only read. Not possible -> gap: name the risk.
