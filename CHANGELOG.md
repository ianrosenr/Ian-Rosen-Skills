# CHANGELOG

Each skill file has its own semver (`metadata.version` in SKILL.md; `version` of each agent in rules/contracts.json). Minor = new rule or behavior. Patch = wording. Every bump: a line here.

## 2026-12-28: tests run in parallel
- architecture 2.32.0, quick-talk 1.2.0: the default stack for new apps names pytest-xdist with `-n 4`.
- GitHub Actions runs the full test suite with `-n 4` on each PR (`.github/workflows/tests.yml`). Agents run only the tests for the changed code (CLAUDE.md).
## 2026-12-29: report review 0129-0149
Why: the daily report review found two problems in the reports 0129 to 0149.
- shipit 2.16.2, `provider_codex.py`: a session with no token count and a model that has a price gives no `no_price`. Before, the report said that `rules/providers.json` had no price and that the cost limit did not count. Both lines were false. The cost of that session stays `not known`. New case in `tests/test_each_provider.py`.
- planner-wave 1.3.0, planner-hand 1.2.0 (`parts/planner-tiers-approach-write.md`): each test of Tests asserts a result that the code before the change does not give. Why: reports 0142, 0144 and 0148 each had a second review round for one finding only, a test that also passed without the change. In 0142 and 0144 the reviewer named the test of the spec as the cause. Report 0130 has one more such finding. The implementer rule "see it fail" stays.

## 2026-12-28: shipit home shows that a build moves
- The row of a work chat with a build, and the row of its PR, show one line that changes in place: the step and its minutes. It also says when the build waits for tests or for the checks of GitHub.
- The chat gets one short message for each major step only, and one after 15 minutes with no progress.
- The page of an item shows only the major steps. The single actions are behind **Details**.
- shipit keeps in `state.json` when each agent started, if the checks of the repo passed, and when the PR opened.
- home-work 2.2.1: it no longer says that the chat shows each step.
- shipit 2.18.0: `steps.log` also says if the checks of the repo passed or failed, before each review.
- The line, the major steps, **Details** and the message with no progress work the same for agents of each provider. New cases in `tests/test_each_provider.py`.

## 2026-12-28: the lead agent can stop a chat
Why: owner, 2026-12-28: "you should be able to stop the chats yourself".
- home-lead 1.5.0: `act.py stop-chat <chat id> ["<text>"]` does the same as **Stop** in a separate chat. With a text, the agent gets it after the stop. Only when the owner asks for it.

## 2026-12-28: each typed skill in a full talk on real Codex
Why: owner, 2026-12-28: "i need codex and claude to both be able to review implement grill architect run security skill etc." Result: docs/providers.md, "Typed skills on each provider".
- quick-talk 1.1.0: the question "Build it?" names the push, the PR and the merge, so the yes approves them in plain words. A build command that cannot start is never replaced by a build in the talk: the agent asks for the permission, or gives the owner the command. On Codex the sandbox stopped `quick.py`, the automatic review of Codex refused the command ("they did not explicitly authorize this sensitive remote publication and automatic merge"), and the talk then wrote the tool itself. "with Bash `run_in_background`" is now "in the background, when your shell tool can do that".
- `roles.py`: a program that does not load the plugin gets two more lines after the text of a typed skill. They say that `/irs:<name>` is `irs <name>` in a terminal, and `/irs:shipit` is `shipit`. Codex ended each talk with "run `/irs:architecture`", and it has no such command. The session in Claude Code does not change.

## 2026-12-28: shipit runs on each provider
Why: owner, 2026-12-28: "I need shipit to be provider agnostic. I need to be less dependent on claude as the only provider to run shipit." Guide: docs/providers.md.
- `shipit provider <name>` names the program that runs each agent and each typed skill on this Mac. No choice: `auto`.
- `shipit provider auto` (the default): shipit chooses the provider at the start of each session. Owner, 2026-12-28: "it selects automatically, so different providers need to be able to do everything. the selection will depend on usage limits I am hitting." The first signed-in provider of `rules/providers.json` below 90 % of its usage limits runs the session (`providers.resolve()`).
- A session that stops at a usage limit runs again from its start on the next provider. Its provider counts as full until its limit starts again. Half-done work of a build goes to an `old/` branch.
- `skills/shipit/usage_limits.py` keeps the usage of each provider in `~/.config/shipit/usage.json`. The adapter of each provider reads it (`usage()`), and shipit home uses the same reader.
- reviewer-round1 1.7.1, reviewer-round1-docs 1.4.1, reviewer-later 1.8.1, reviewer-comments 1.6.1, security-reviewer 1.0.1, quick-check 1.0.1, quick-check-2 1.0.1, home-lead 1.4.1, home-work 2.1.1: new limit `never_edits`. `hooks/agent_guard.py` blocks the edit tool of a program for these modes (`IRS_NO_EDIT`). In Claude Code these modes had no edit tool before, so nothing changes there.
- New mode `ui` in `rules/contracts.json`: `irs ui` starts the ui skill on each provider.
- A headless Codex session writes its events to `session-<label>-events.jsonl` while it runs. `provider_codex.actions()` makes short steps of them.
- `tests/test_each_provider.py` runs the same cases for each provider of `rules/providers.json`. `tests/test_auto_provider.py` tests the choice and the usage limit.
- `sessions.headless()` is the one start of a headless session. Each provider has one adapter, `skills/shipit/provider_<name>.py`. New: `provider_claude.py` (the code that was in `contracts.py`, `sessions.py` and `roles.py`) and `provider_codex.py`.
- Codex: the same hook stops a push, a PR and `--no-verify`. A sandbox limits the folders. A thread stops a session at the cost limit of its contract, with the prices of `rules/providers.json`.
- Each session records its provider. One more prompt to a session goes only to the program that started it.
- Reports: the row `agent types` names the provider. A cost that is not known is not shown as 0.
- `roles.py` updates the skills with `git pull` when the program of the provider does not install them.
- CLAUDE.md has the rule: nothing specific to one provider outside its adapter. AGENTS.md is a link to CLAUDE.md.
- grill 2.16.1, architecture 2.31.1, ready 2.25.1, research 1.10.2, implementme 2.0.1, quick 2.0.2, retro 2.0.1, shipit 2.15.1: no `model:` line. The modes grill, architecture, ready and research have a `level` in `rules/contracts.json`.
- planner-wave 1.2.1, planner-hand 1.1.1, planner-answer 1.0.1, research-agent 1.0.1, asking.md 1.0.1: the texts name no tool of one program ("your question tool", "your tool that writes a file").
- `usage_stop.py` reads the limit message of `sessions.headless()`, which is the same for each provider and has the full time. Before, it read the words of Claude Code. Work that stopped because each provider is full starts again when the first limit ends.
- Messages for the owner say "your coding agent", not "Claude". The PR of quick ends with "Built by /irs:quick".
- A change of `.codex/` is an agent permission: the PR does not merge by itself.

## 2026-12-28: shipit home works with each provider, and selects it by itself
Why: owner, 2026-12-28: "I need shipit to be provider agnostic. [...] if I decided to switch providers tomorrow, I want the path of least resistance possible", "include the ui as well. I primarily use the ui for development now", and "it selects automatically, so different providers need to be able to do everything. the selection will depend on usage limits I am hitting". Before, the lead chat and each work chat were always Claude, and a Codex chat had no limit of its contract. Guide: docs/home.md, "Who runs the agents".
- New control "Agents run on" in the list on the left: **Automatic** (the default), Claude or Codex. With Automatic, the line below it says who runs new work now, and why (`providers.resolve`). Only an installed program can be selected. A program that is signed out starts its sign-in.
- New `home/chosen.py`: it reads the choice and the usage in a thread, and keeps the last answer. No request of the window, no lock of the chats and not the start of the app wait for the usage.
- With Automatic, a chat of each kind stays with its provider. It moves to the next provider only when its own one is full, and it does not move back. Its messages stay, a line in the chat says what changed, and the new agent gets the last messages.
- A turn that fails with the usage limit: the app sends the message again to the next provider only when the turn did no work. Else the new agent learns with the next message that the work is not complete. Each provider is full -> the chat says it with the time. The adapter of each provider knows the error of its program (`USAGE_LIMIT`, `limit_end`), and the chat marks the provider as full for shipit (`usage_limits.mark_full`).
- A provider that the owner selected keeps its chats, and the lead chat moves to it when it rests.
- A chat with no named provider uses the provider that runs new work: the lead chat, a work chat, a chat about a repo, and a chat with the planning agent. Before, it was Claude.
- The default model of a Codex chat is the model of its level (`providers.model`), as for Claude. Before, it was the model of the Codex settings. The choice of the owner for one chat still counts more.
- New `skills/shipit/provider_codex_hook.py`: each Codex session, in a build and in the app, approves only the guard hook of shipit. Before, the start option turned the approval off for all hooks. Codex does not accept the guard -> no session starts.
- A Codex chat and a typed skill on Codex use the automatic review of Codex (`auto_review`). Codex does not ask the owner about each command any more. Why: owner, 2026-12-28: "codex is asking me everytime it wants to run a command".
- A Codex chat writes no trusted folder in the config file of the owner.
- `home/codex_client.py`: a Codex chat gets the environment of its contract, so a work chat cannot push. Each command and each call of the edit tool goes through `hooks/agent_guard.py` (`provider_codex.HOOKED`), so no Codex chat merges, and the lead chat and a work chat cannot use the edit tool. The network is on, so the lead agent can talk to the app. Measured with Codex 0.166.0. docs/home.md, "What can happen without your yes", has the limits that are left.
- **Clear context** starts a new conversation with Codex too.
- An item shows the actions of Codex agents too, and "Runs on" names the provider of the step. `skills/shipit/sessions.py` writes `session-<label>-start.json` (`{provider, model}`) at the start of each session, and `home/progress.py` reads the events of a Codex session with `provider_codex.actions()`.
- `skills/shipit/usage_limits.py`: new `used()` and `ends()`, which read no file. Each adapter has `limit_end(session, said)`.
- New docs/models.md: which OpenAI and Gemini model matches Opus and Sonnet, with prices, benchmark numbers and sources. `rules/providers.json` gets `usd_per_million` for the Codex models.
## 2026-12-28: tests are safe to run in parallel, and slow tests are found
Why: the owner asked for the useful parts of an article about pytest speed (https://medium.com/@ayoubebounaga/optimizing-test-execution-time-with-pytest-from-bottlenecks-to-speed-gains-7cd9d2b4bca5). Parallel tests that share a port or a file fail at random.
- `rules/parts/test-setup.md`: each test has its own port, files and database. Tests that must share one get `xdist_group`, which works only with `--dist loadgroup`. New tests run one time with `--durations=5`.
- implementer-build 1.5.0, implementer-fix 1.6.0, implementer-comments 1.4.0, implementer-fix-comments 1.5.0, quick-build 1.2.0: they get these rules.
- reviewer-round1 1.7.0, reviewer-later 1.8.0, reviewer-comments 1.6.0: a shared fixed resource is a finding. So is a group mark that does nothing.
- Not used: `pytest-order`. The rule stays that no test depends on the order.

## 2026-12-28: tests share their slow setup
Why: owner, 2026-12-28: "I want to make sure that when pytests are written, it does it in the style that all of the startup stuff is reused to make tests faster". No rule named fixtures. One fixture of this repo started a web server for each of 249 tests, and each stop took 0.5 s.
- New part `rules/parts/test-setup.md`: use the fixtures that the repo has, do slow setup one time, and give each test its own data. It also stops fixed waits.
- implementer-build 1.4.0, implementer-fix 1.5.0, implementer-comments 1.3.0, implementer-fix-comments 1.4.0, quick-build 1.1.0: they get this part. An implementer puts a new fixture in the test file, because a change of `conftest.py` never merges by itself.
- reviewer-round1 1.6.0, reviewer-later 1.7.0, reviewer-comments 1.5.0: slow setup that is done again is a finding. So is a shared fixture that a test changes.
- planner-wave 1.2.0, planner-hand 1.1.0: they name the fixtures to use under `reuse`.
- No separate agent for tests: the implementer writes a test and then its code in one session. Two sessions need a handoff for each wrong test.
## 2026-12-28: short PR text with one real run
Why: owner: the Done-when text in the PR was very complicated.
- A PR of shipit, of a comment run and of a work chat has a summary, one real run (`## Proof: a real run` or `## Proof: no real run`) and `## Before you merge`.
- The full check of each Done-when item is in `proof-check.md` in the run folder, with its pictures (`skills/shipit/stored_check.py`).
- `pr_proof.py` accepts the new form. The old form still passes.
- reviewer-round1 1.6.0, reviewer-round1-docs 1.4.0, reviewer-later 1.7.0, reviewer-comments 1.5.0: they give `real_run` and `before_you_merge`.
- retro 1.1.1: the new section names.
- The public fields of a reviewer (`real_run`, `before_you_merge`) never name a security finding or describe a hole.
## 2026-12-28: one item is built on each open PR
Why: in a chain of items, 48% of the time was the wait for a merge. Owner, 2026-12-28: "i like the idea of this but i dont want more than one branch off of something i havent merged in order to keep it controlled".
- shipit 2.16.1: The new build behavior works with the changes for each provider.
- shipit 2.16.0, new `on_pr.py`: while a PR waits for the owner, shipit builds and reviews one item that needs it. This replaces "it builds after the merge, from main" of shipit 1.37.0. Nothing is built on that second item.
- The second item has no PR before the merge of the first PR. Then shipit puts its branch on main and opens its PR.
- The first PR changed before its merge -> the reviews of the second item run again. It changed in the same lines -> the second item is planned and built again, and its old work stays in a branch `old/...`.
- The second item takes one of the 4 places.
- shipit home also starts such an item again after a usage limit.

## 2026-12-28: less waiting in shipit home, and work goes on after a usage limit
Why: owner, 2026-12-28: "identify and fix all bottlenecks so that while im using the new ui, things are happening extremely efficiently and my usage is maximized". That day a limit ended at 16:00, and no work started again before 17:42.
- shipit 2.15.0, new `usage_stop.py`: it reads the usage limit and its end from the last words of a session. A session that stops there gets no second prompt, because that cannot work.
- shipit home starts the stopped work again after the limit: a run, a build of a work chat, and the correction of a conflict. Before, each one stayed `failed` until the owner pressed a button.
- The app asks GitHub about all repos at the same time (0.8 s in place of 2.9 s for 4 repos), and also when a build of a work chat ends.
- The lead agent gets the end of a run one time. Before, it got it two times, and that could cost a second answer.
- The chat keeps its elements while an agent writes: an open line of steps stays open, and a selected text stays selected.
- New `.gitattributes`: git keeps both sides of this file in a merge, so it needs no agent. GitHub can still show the conflict until the app merges main into the branch.

## 2026-12-28: one PR with all open work
Why: owner, 2026-12-28: each PR adds text at the top of this file, so each merge made a conflict in all others. The entries below keep the version numbers of their own branch. These numbers count:
- implementer-build 1.3.0, implementer-fix 1.4.0: the texts for a work chat and the short Bash output together.
- home-lead 1.4.0, home-chat 1.4.0: all changes of the branches together.
- home-work 2.1.0: the build script writes the proof and opens the PR. The agent of the chat checks the proof with `pr_proof.py check` before it says that the work is done. A message of the lead agent counts as one of the owner.
- A chat starts only its own build: each chat has its own key. `act.py tell` says when the chat asked something in its text, or is compacted.
- The proof of a work chat passes the check `proof` also for a changed skill text and for a page with only a test. The lines after the proof of a PR of shipit stay.
- A question in the text shows also while a build of that chat runs. A PR from a fork gets no chat of its branch.

## 2026-12-28: the work of a work chat is built and reviewed like an item
Why: owner, 2026-12-28: "I want to make sure changes you are making in these chats follow a shipit like structure, where instructions are given [...], then the correct agents run in siloed context, it gets reviewed, and then the security skill runs as well if needed". Before, one agent did it all, and nobody reviewed it.
- New `skills/shipit/work.py`, with `work_md.py` and `work_body.py`: implementer, review and security review at the same time, at most two corrections with a review each, then the push and the PR. It uses `rounds.py` and `build.py`. No clean review -> no push.
- home-work 2.0.0: it writes the instructions and starts the build. It has no Edit and no Write, and it cannot push. It uses Sonnet. Owner: Opus only for the reviews. The instructions are as small as possible.
- New `home/builds.py`, and `act.py build` and `continue`: the chat shows each step. **Stop** ends the agents too. A build goes on when the app starts again.
- New texts `implementer-work` and `reviewer-work`, only for a work chat: implementer-build 1.2.0, implementer-fix 1.3.0, reviewer-round1 1.5.0, reviewer-round1-docs 1.3.0, reviewer-later 1.6.0. An item of a plan gets the same texts as before.
- home-chat 1.2.0: a change of a PR with no item goes through a work chat. The card of the PR of a work chat opens that chat.
- `build.py`, `run_lock.py`: the push, the PR, the end of a run and its stop are shared steps. An item builds as before.
- `worktrees.py`: half-done work in the middle of a merge conflict is kept too. Before, git refused and the build could not go on.
- `security_review.py`: a review that was not necessary shows `not needed`, not `clean`.
- CLAUDE.md: shipit home is only a layer on top of shipit. Why: owner, 2026-12-28.
## 2026-12-28: each chat of shipit home shows its model, and the owner can change it
Why: owner, 2026-12-28: "I want to be able to see the agent that is currently in use at all times in any chat. and then have a dropdown to select differently if needed". The window showed only "Claude" or "Codex".
- The line above each text box shows the program and the model that the program reports. No report yet -> it says "selected".
- The same line is a dropdown. The conversation stays: Claude Code gets `set_model` in the open session, and Codex gets the model with its next turn. The choice is for one chat and stays after a restart.
- New `home/models.py`: the list of models, from the installed programs. The server refuses a model that is not on it.
- `claude_args()` of `contracts.py` takes the model that the owner chose. The defaults stay in `rules/contracts.json`.
## 2026-12-28: paste images in the chats of shipit home
Why: owner, 2026-12-28: "I need to be able to paste images in chats as well." A chat took only text, so the owner could not show a screenshot to an agent.
- Paste one or more images in the text box of each chat, for Claude and for Codex, also while the agent works. A preview shows, and the message needs no text.
- New `home/pictures.py`: it checks the type and the size, and keeps the images in the folder of the app. They go away with End chat, Clear context and Done.
- A Codex model that cannot see images: the chat says so, and Codex does not get the message.
- A message can have 28 MB. Each other request keeps the limit of 1 MB.
- A text for an item with no chat yet stays with that item. Before, it moved to the next item that you opened.
## 2026-12-28: Sonnet writes IMPLEMENTME.md in a wave
Why: owner, 2026-12-28: "I want sonnet to write the instructions now as well for shipit waves". Before, on the same day: "opus to review only".
- planner-wave 1.1.0: the model is `sonnet`, not `opus`. Its rules, its cost limit and its time limit stay the same.
- The reviewers, the security reviewer and the typed `/irs:implementme` stay on `opus`.
- Known risk: the gap check of this agent is the only check before the build in wave mode. Nobody compared Sonnet with Opus for this step.
## 2026-12-28: corrections for the agent that corrects conflicts
Why: the review of PR 134 came after its merge and had findings. The model is a choice of the owner, 2026-12-28: "change the conflict agent of PR 134 from Opus to Sonnet".
- An answer or **Try again** starts no agent while a chat or a run uses the branch, or while a correction of the repo runs. A stopped rebase also counts as use.
- A `plan.md` that one side does not have goes to the agent. The comment and the card name each file that had a conflict. The texts of others reach the agent only as data.
- conflict 1.1.0: Sonnet in place of Opus.
## 2026-12-28: a button Compact in each chat of shipit home
Why: owner, 2026-12-28: "add a button where I can compact a chat. doesnt matter what model or providor im using, i should still be able to use a compaction algorithm". Before, there was only **Clear context**, which loses everything.
- New `home/compact.py`: the agent writes a summary with fixed headings, and a new conversation starts with the rules of the chat and that summary. One way for Claude, Codex and each model: it needs only a message and an answer. The old conversation stays until the new one answered.
- The summary is marked as data for the new conversation. An order in it is no order of the owner. The new conversation also gets the messages of the owner from the record of the app, and only they can show a permission. During a compaction Claude can use no tool, and Codex can change no file.
- The chat keeps all messages, and shows the context before and after. A failure changes nothing and gives its reason.
## 2026-12-28: a test container for shipit home
Why: owner, 2026-12-28: "I need a test version of this image too so that I can see proof in mrs that I know the change is working", and then: one container that is "a replica of the live app", "It never runs when nothing is tested".
- New `tests/try_home.py` (`start <branch>`, `stop`) and `tests/try_home_app.py`: the page and the app of a branch, with the made-up data of `tests/home_world.py`, next to the real app. A second agent waits. It ends by itself after 60 minutes.
- The name, the ports and the restart rule of the container come from `IRS_HOME_*`. The values of the real app are the default.
- CLAUDE.md and docs/home.md: a PR that changes the window has pictures from the test container.
- Outside the sandbox, the test container runs only the start code and `compose.yaml` of its own folder. Docker gets only the image files of the branch, with no link. The app of the branch cannot run the real `ps`.
## 2026-12-28: shipit home shows the questions of chats under "Waiting on you"
Why: owner, 2026-12-28: "this is in a chat section, this is a question, this needs to be in waiting for you". A chat that ended its message with a question stayed under "Chats", so nothing showed that it waits.
- A PR that an agent works on moves to "Working", and the PR and its chat are one row. It comes back when the agent stops. New `home/waiting.py` makes the state of the lead agent say the same. Why: owner, 2026-12-28: "it should move it back to working".
- New `home/question.py`: a chat waits when the last paragraph of its last message has a question. It reads the saved messages, so it also works for older chats and after a restart.
- "Waiting on you" has three parts, each with its count: PRs, Questions and Tasks (new `home/web/waiting.js`). An item shows one time: its chat asks something -> it is under Questions.
- The state of the lead agent names the chats that ask.
- home-chat 1.3.0 and home-work 1.3.0, new part `home-question`: a question that needs an answer goes in the last paragraph, and no other question goes there. Two open PRs use the numbers between.
## 2026-12-28: drag the borders in shipit home
Why: owner, 2026-12-28: "I want this to have sort of a tmux feel to it where I can resize and drag the windows out to different widths and lengths".
- New `home/web/layout.js` and `layout.css`: drag the border between two panels, or focus it and press the arrow keys. A double click gives the normal size.
- You set the size of the list, the open item, and the facts of the item. The sizes stay after a reload. No panel becomes too small to use.
- A window of 1080px or less has no borders, as before.
## 2026-12-28: shipit home shows each command of an agent, with its output
Why: owner, 2026-12-28: "I'd love a terminal built into shipit so you can run terminal commands deemed safe by auto mode". The owner selected "Agents run, I watch". Before, the window showed one short line for each command and no output.
- New button **Terminal** on each chat, for Claude and Codex: the full command, its output, and if it works, succeeded, failed, was refused or was stopped. The agents get no new rights.
- New `home/commands.py`: one file for each chat, so the commands are there after a restart. The app deletes it with Clear context, End chat and Done. It cuts a long output, removes color codes from it, shows control characters of a command as their codes, and hides text that looks like a key.
- New `home/web/terminal.js`: the panel. It shows an output only as text.

## 2026-12-28: conflicts of a PR are corrected by themselves
Why: owner, 2026-12-28: "I dont ever want to see linked prs with conflicts for me to review. unless the conflict is meaningful decision I need to make, then just resolve it automatically". Before, only the check boxes in plan.md were solved, and only while a run went.
- New `home/conflicts.py` and `skills/shipit/conflict_pr.py`: an open PR of the owner has a conflict with main -> an agent corrects it in its own worktree, and the script checks and pushes the result. One try for each pair of commits. **Stop** turns it off, also in a repo with no plan.md.
- New mode conflict 1.0.0: it corrects what is clear, and returns one question when the owner must decide. The card of the PR shows the question. `hooks/agent_guard.py`: its role never pushes.
- The card and a comment on the PR name the files that the agent changed. `automerge.py` did not change: such a PR waits for the owner.
- shipit 2.14.0: `PR, conflict` asks nothing of the owner any more. home-lead 1.3.0: it knows that the app corrects conflicts.

## 2026-12-28: shipit home shows how much of the plans is used
Why: owner, 2026-12-28: "add live usage statistics in the top left corner showing my current session limit, the weekly and fable for claude along with all of my other providers that I have authenticated with. make it fun graphics".
- New `home/usage.py`: the limits of Claude (`usage_report` of `/usage`) and Codex (`account/rateLimits/read`), from the installed programs. No model call, and the app sees no login. Every 5 minutes, later after a failure, and never when no window is open.
- New `home/web/usage.js` and `usage.css`: each limit is a lane where a bird runs to a cactus. The text has all facts. An old or missing number says so.

## 2026-12-28: shipit home shows every open PR
Why: owner, 2026-12-28: "i dont see the prs in the waiting on you section". The app dropped each PR with a branch that is not from an item or a plan chunk.
- Each open PR of the repos in the app has a card under "Waiting on you", for any branch and also with no plan.md. A draft and the PR of a chat that still works show too.
- **Ask for a change** is only on the PR of an item: the agents of shipit stop on each other PR. The card points to its chat.
- The chat of a PR from a work chat uses the folder of that work chat.
- An item or a PR that shipit names only by its number gets no second card. The small PR that checks a finished task does not show while the app merges it.
## 2026-12-28: the lead agent writes in a chat that is open
Why: owner, 2026-12-28: "you need to be able to steer existing chats in real time". The lead agent could open and read a chat, but not write in it, so the owner copied text by hand.
- New command `act.py tell <chat id> <text>`. An agent that works gets the text at its next step. The command says if the chat works, starts now, or waits for an answer of the owner.
- The chat shows "From the lead agent" above the message.
- Only the lead agent can use it: it has its own key now. Before, each Claude chat had the same key.
- A message to Codex that comes at the end of its turn starts a new turn. Before, it was lost.
- `act.py chat` also shows the notes of the app, for example an error. `act.py chats` shows which chat asks the owner something.
- home-lead 1.3.0: it sends a message only when the owner asks for it in the lead chat. home-chat 1.2.0 and home-work 1.1.0: a `[lead agent]` message is a message of the owner.
## 2026-12-28: a new work chat stays closed
Why: owner, 2026-12-28: "when a new chat or working item starts, dont automatically open it, keep it closed". Each new work chat took the right side of the window.
- `act.py new` only puts the chat in the list on the left. The right side of the window does not change. `act.py open` still opens an item.
- home-lead 1.2.1: it tells the owner that the chat is in the list.
## 2026-12-28: each PR shows that its change works
Why: owner, 2026-12-28: "I have proof in shipit mrs as a gate where every mr must have proof of it working. this repo should be no different". A work chat only had to say how it tested, and nothing checked it.
- New `skills/shipit/pr_proof.py`: it writes the section `## Proof` in the text of a PR, in the form of shipit (`pr_body.py`), and checks it.
- New check `proof` on GitHub for each PR of this repo, from any tool. It fails when the proof is missing, and says what is missing. Texts in `skills/` and `rules/` are not documentation here, because agents follow them.
- home-work 1.2.0: it proves each result, and calls the work done only after the script finds the proof in the PR. The app gives it the path of the script.
- retro 1.1.0: its PR has the section too. A line in CLAUDE.md tells the same to each other session in this repo, for example the daily report review.
- A PR of shipit: a `run` with a `why` and no screenshot now shows "No picture: <why>". Before, the reason was lost.

## 2026-12-28: shipit home shows what the agents do on an item
Why: owner, 2026-12-28: "I want to be able to view the "working" section in shipit." A row under "Working" had only a name and one word, and did not open.
- New `home/progress.py`: the step, its start, the line of plan.md, the PR and the newest actions of the agents, from the session files of Claude Code. It gives no full command, search word or output, because they can hold a secret.
- A row under "Working", also "Your comments on PR ...", opens a pane that only shows facts and updates every 3 seconds. The item waits for the owner -> its card comes in the pane.
- A separate chat is under "Working" while its agent works, and under "Chats" when it stops or asks the owner something. Why: owner, 2026-12-28.

## 2026-12-27: shipit home starts the builds by itself
Why: owner, 2026-12-27: "if the tasks dont need me, why not just start the task or shipit wave automatically? there is a bottleneck where the actions need to be started by me". The app showed "Can start" and waited for the Build button, also after each merge.
- New `home/auto_start.py`: an item can build and nothing waits for the owner first -> the app starts shipit about one minute later. It starts one time for each state of main and the items, so a run that changes nothing never repeats.
- It does not start after Stop, with `approve-plans on`, after the owner closed a PR, or when 4 PRs wait for the owner. The list shows the reason.
- **Stop** also works when no run goes: the app then starts nothing in that repo until the owner presses Build.
- home-lead 1.2.0: it does not ask the owner to start a build any more. A message of the app is still no request to start one.

## 2026-12-27: each plan reaches a working version early
Why: owner, 2026-12-27: "creating backup passwords and testing them for example should not come before an initial working version. I need versions where it works before I take on the less critical aspects of the application." In content-studio, the AI worker on the server waited for the backup and for the test of its login.
- plan-rules 1.1.0: new part `Versions`, the one place of the full rule. A plan is a list of versions, and each one works from start to end. Version 1 is the real infrastructure with the smallest app on it. Backup, restore tests and monitoring come after the core versions. Access security is never late: a part that is not built has it in the same item, or waits for it. The protection of a built part goes before the other open items. An item never waits for a later version. A removed mark leaves its real needs in its place.
- architecture 2.31.0: the first session agrees on the versions before the chunks. The rule "the first release is one chunk that joins what the earlier chunks built" is gone: it put the first working version last. A chunk session checks the marks against the versions.
- grill 2.16.0: late work that the user mentions goes to a later chunk. A new feature chunk gets a version and its place, not always the last place.
- ready 2.25.0: work that comes too early, and a wait for a later version, are blockers. A decision where the user accepted the risk satisfies the data-loss check, only for a loss that the missing backup causes.
- ready also corrects each decision row that the answer about the risk makes false.
- architecture and ready offer versions for an old plan. No chunk or item gets a new number. A no is recorded in `## Chunks` as `Versions: none`: no new offer, and the access security rule stays in force.
- `plan-template.md`, README, docs/shipit.md: a chunk header ends with `| version: N`. The scripts read it with no change (new `tests/test_plan_versions.py`).
- New case ready/backup-before-first-version (not run: skill tests are paused).

## 2026-12-27: the lead agent opens work chats, and can start from zero
Why: the lead agent could not open a session for work that is not in a plan, so the owner had to paste its text in a terminal. The lead chat also had no way to clear its context.
- home-lead 1.1.0, new mode home-work 1.0.0, new `home/work_folder.py`: `act.py new` opens a chat that starts to work at once, in its own worktree. It opens a PR and never merges. The lead agent opens one only when the owner asks for work.
- The app also shows the repos in `~/.claude/shipit/repos.txt`, with or without a `plan.md`.
- New button **Done** on each item that waits: it leaves the list, and its chats are wiped from the window (new `home/checked.py`). For an owner task, the app also checks its box in plan.md with a small PR and merges that PR (new `home/plan_tick.py`). Why: owner, 2026-12-27: "there should be a way to manually check it and have the conversation wiped", and "merges that just change the plan are always allowed to go without my approval".
- After the Merge button, the app makes sure that main has the item checked in plan.md. The rules of the three chats say who can change plan.md. Why: owner, 2026-12-27: "I really want to ensure that with the new frontend changes, the state of plan.md is always taken care of".
- home-chat 1.1.0: the owner says that a task is done -> the chat starts the same step with `act.py done`. Before, no chat could finish a task, because an agent never merges.
- The app fetches main once a minute, so a task that is checked on GitHub leaves the list.
- New button **Clear context** on the lead chat. The old messages stay in a file.

## 2026-12-27: shipit home is always ready
Why: owner, 2026-12-27: "i just want it to always be ready, i dont want to have to start a terminal. once i go to the webpage, it should be good to go".
- `irs home` makes macOS start the app at each login and after a crash (new `home/service.py`). `irs home stop` ends that. The app also opens Docker Desktop, and starts again for a new version of the skills when nothing works.
- A browser stays logged in for one year. A new browser gets in when the owner presses Allow in a dialog of the Mac.

## 2026-12-27: an app to talk to shipit
Why: owner, 2026-12-27: "in the your turn section of shipit, I need to be able to talk to claude", and "an agent I can talk to at all times as kind of a home screen". The example is Infinitary.
- New `irs home` (`home/`, guide: docs/home.md): one window with a lead agent for all repos, a card for each item of `YOUR TURN`, and a separate chat for each item, with Claude or Codex. It uses only Python and a browser. The start of the two programs follows Infinitary (MIT, `home/LICENSE-infinitary`): the app never reads a login.
- The container `shipit-dash` on port 4747 serves the page of the app (`home/container/`). It replaces the page of the branch `shipit-ui`.
- New modes home-lead 1.0.0 and home-chat 1.0.0.
- shipit 2.13.0: the end of a wave also writes `.git/shipit/wave-result.json`, and `YOUR TURN` names `irs home`.
- `hooks/agent_guard.py`: an agent of the app can push a branch, but it never merges and never pushes to main.

## 2026-12-27: the implementer keeps a Bash output short
Why: daily report review of reports 0123 to 0128. In 2 of the 6 reports, the first build session printed many files in one Bash call. The output was too long and went to a file, and the session paid one more model call for each such file to read it: 4 calls in total. The reviewer has this limit since reviewer 1.18.0, and no review of these 6 reports had the problem.
- implementer-build 1.2.0, implementer-fix 1.3.0, implementer-comments 1.2.0, implementer-fix-comments 1.3.0 (`rules/parts/implementer-common-rules.md`): a Bash output stays below about 25,000 characters. Many large files -> two or more Bash calls in the same reply.

## 2026-12-27: the terminal is pleasant to look at
Why: owner, 2026-12-27, a screenshot of a run in a terminal of 56 columns: "very unpleasant to look at". The old texts broke words at the edge and used internal names.
- shipit 2.12.0, new `terminal.py`: one place for the width, the colors and the line breaks. Each text of shipit fits the terminal and breaks between words.
- New `board.py`: the progress of a wave is one table that changes in place, with plain stages (planning, building, review 1, fixing, your review). `wave.log` keeps each line. No terminal (a file, a test): one line for each change, as before.
- The start text is a short list with numbers of what the owner can do now. The settings show only when one is not the default.
- The end text fits on one screen: a PR has its link, one line to check and its merge command. An owner task has one line and the command that opens its steps. Before, two guides printed in full and hid the PRs. A PR of another repo gets the merge command of that repo. The steps of an owner task are in `.git/shipit/owner-T-<n>.txt`, and the tests that only the owner can run are in one script, `.git/shipit/test-<PR>.sh`.

## 2026-12-27: the end of a run is easy to read
- shipit 2.11.0: the text at the end of a wave has three parts: `DONE`, `WAITING` and `YOUR TURN`. Each item has its name, its link and a short list of reasons. `YOUR TURN` is last, and its steps have numbers. Lines wrap between words, and a terminal shows colors. The progress lines no longer repeat the review reasons: `wave.log` keeps them. An open PR of an earlier run shows its link.
- shipit 2.11.0: `YOUR TURN` gives full steps. A PR has the steps of its review, with its links, the merge command and the command for comments. A result with no full proof says why. A waiting item names the step that it waits for.
- New mode owner-guide 1.0.0, new `owner_guides.py`: an agent writes the steps of each task that only the owner can do. shipit keeps them, and writes them again only when the task or its decisions change. Why: owner, 2026-12-27: an ID, or "read plan.md", is not an instruction.
- reviewer-round1 1.4.0, reviewer-later 1.5.0, reviewer-comments 1.4.0: a result that only the owner can test has the command for the owner. The PR and the end text show it.

## 2026-12-26: a skill for UI faults
- New skill ui 1.0.0, `/irs:ui [page, file or fault]`: it finds and fixes weird interactions, spacing and formatting faults on phone and desktop. Fork of Vercel's Web Interface Guidelines (MIT). It loads only when the owner types it (`disable-model-invocation: true`). Why: owner, 2026-12-26, after a test on protein-pantry.
- shipit 2.10.0, new `page_files.py`: file names decide whether an item changes a page, never an agent. A repo can have a list `## UI files` in AGENTS.md. A repo with a page and no list: each `.js`, `.mjs` and `.ts` file counts.
- implementer-build 1.1.0, implementer-fix 1.2.0, implementer-comments 1.1.0, implementer-fix-comments 1.2.0: they get the UI rules (new `added/implementer-ui.md`) when a `touch` file or a changed file is a page file.
- reviewer-round1 1.3.0, reviewer-later 1.4.0, reviewer-comments 1.3.0: the browser rules also come for a file of that list.
- Not tested with a real model. Look at the first PRs that change a page.

## 2026-12-26: a security agent for each item
Why: owner decision, 2026-12-26. In a test on 10 old items it found holes that the reviews missed (docs/token-management.md, "Security agent").
- shipit 2.9.0, new `security_review.py`: an agent that only reads looks for security holes at the same time as review 1. Its findings go into review 1 with the ids `S-<n>`, so the implementer fixes each one, also a `low` one. It needs Node.js 18 or later. It could not run -> shipit does not merge the PR alone.
- New `vendor/security-audit/`: the files of Cloudflare's security-audit skill (MIT) that a review of one change needs, at a fixed commit. It has no `SKILL.md`, so no other session loads it. Only shipit starts the review.
- New mode security-reviewer 1.0.0.
- implementer-fix 1.1.0, implementer-fix-comments 1.1.0: how to fix or dispute an `S-<n>` finding. It picks a missing limit itself and does not ask the owner.
- reviewer-later 1.3.0: when to withdraw an `S-<n>` finding. A line that fixes a finding is in scope.
- Not tested with a real model: the new rules of the implementer and of the reviewer. Look at the first 10 items: rounds, disputes and cost.

## 2026-12-26: a setting never starts a build
- shipit 2.8.0: `shipit auto-merge on|off`, `approve-plans on|off` and `learn on|off` change only the setting, as `edge-cases` and `flow` did. Before, they also started a wave. A setting with a PR number still starts the work on that PR. Why: owner, 2026-12-26, after a change of a setting started a wave by mistake.

## 2026-12-26: a reviewer never uses a login of the owner
- reviewer 1.2.0 (4 texts): it never uses a login of the owner to run or test the app, also when the spec gives the command. It uses a false login, or it writes `not run` in `notes`. Why: in a replay, one reviewer ran a live check with the owner's real token file.
- quick 2.0.1: `quick.py` stops in a repo that has a `plan.md`, as its rules said. The talk and the script look for the exact name in git. Before, a Mac took a file `PLAN.md` for it.
- The Stop hook of this repo skips the shipit sessions.

## 2026-12-24: each agent has its own text, its own tools and a contract
Why: owner decision, 2026-12-24 (the review of what each agent loads). An agent gets what its job needs, and nothing more.
- New `rules/`: one text for each mode of each agent, made from shared parts by `join.py`. `contracts.json` has the model, the tools with the reason for each, the limits, the input and the output. Each contract starts at version 1.0.0.
- shipit 2.7.0, new `contracts.py`: it makes each start command from the contract. The rules go in the system prompt, and the task comes through the input of the session. Each agent has a cost limit and a time limit. A session gets its own folder for temporary files.
- shipit, new `repo_checks.py`, `review_input.py`: the script runs the checks before a review and gives the result to the reviewer. The reviewer runs none of them again.
- implementer: 4 texts (build, fix, comments, fix of a comment run). It has only Read and Bash: past implementers wrote files with Bash.
- reviewer: 4 texts (round 1, round 1 of documents only, later rounds, comments). The parts for a page and for the question tiers come only when they count.
- planner: 3 texts (in a wave, with the owner, only the open questions). New `plan_input.py`: the session gets the project files and the facts at its start. New `plan_check.py`: it pastes the decisions and checks the form before the session ends. The script makes the branch.
- `repo_state.py`: after a review, shipit also compares the branch. A new file that is not in git is named in the report. It does not compare other branches and the stash: items that build at the same time share them. The Learn writer gets the same check: a change by it stops the build.
- grill 2.15.0, architecture 2.30.0, new `research/ask.py`: a question that needs a fact from the web goes to the research agent, each time. These two skills have no web tools and no research rules. They do not ask "Research before we start?" any more. Why: owner, 2026-12-24.
- research 1.10.1: only the owner starts this skill.
- quick 2.0.0: each session has its own complete text. It stops on open gaps and on changes that are not committed. A changed deploy, CI or secret file always waits for the owner. It needs the launcher now: `irs quick`.
- implementme 2.0.0, retro 2.0.0: they start from the launcher only. Typed in Claude Code, they give the command.
- ready 2.24.0: it also reads the notes of the planner.
- Removed: `agents/`, `shipit/implementer.md`, `shipit/reviewer.md`, `quick/build.md`, `check.md`, `page.md`, `implementme-template.md`. Their rules are in `rules/`. `architecture/page/instructions.md` only names the new files, because the `AGENTS.md` of older repos has its path.
- reviewer 1.1.0 (4 texts): report everything in round 1. A case that does the wrong thing is a finding, or a note with the reason. Why: in a replay of 10 old items, 1.0.0 found 11 of 17 known bugs and the old reviewer found 13. It saw two security holes and did not report them.
- Not tested with a real model: the other new texts. Look at the first 10 items: rounds, stops and cost.

## 2026-12-24: the skills use the new project files
- grill 2.14.0, architecture 2.29.0, ready 2.23.0, implementme 1.31.0, research 1.10.0: decisions are in `docs/decisions.md`, hosting is in `docs/hosting.md`, facts about other repos are in `docs/outside-systems.md`, a research has its own file. plan.md keeps the purpose, the chunks and the items. The decision map, the decision log, "Done so far" and the rules above the chunks are gone. New `grill/plan-rules.md` has the rules for chunks and items. Why: owner decision, 2026-12-24: each fact has one place.
- implementme 1.31.0: `decisions_md.py` pastes the rule of each decision. The part "Project rules that apply" is gone: the implementer reads AGENTS.md itself. New: `purpose:`, `notes:` and "Rules of the plan repo".
- implementer 1.22.0: it corrects each sentence that its change makes false, in any file. A decision changes -> it changes the row first, then reads the list of `truth.py refs`.
- reviewer 1.25.0: it runs `truth.py`, compares a changed row with the owner's words, and names an old false text in `notes`.
- ready 2.23.0: it runs `truth.py` and shows the notes of past builds that are still open.
- quick 1.7.0: it stops in a repo with a plan.md and names `/irs:grill <feature>`. Why: owner decision, 2026-12-24.
- Old apps still work: with no `docs/decisions.md`, the skills read the "In force" table of plan.md.
- Not tested: the skill tests are paused. Look at the first 5 plans of each app.

## 2026-12-24: truth.py checks the project files
- shipit 2.6.0, new `truth.py`: it checks that the project files of an app agree (decisions, ADRs, links, D-n in open items, removed files, the diagram). A new error stops the PR. A warning is for the reviewer. `truth.py refs D-n` prints the lines to read when a decision changes. docs/project-files.md has the layout. Why: owner decision, 2026-12-24: each fact has one place.
- `rounds.py`: shipit runs it after each implementer. A new error goes back to the implementer one time.
- `run_report.py`: the notes of the reviewer are in the report too.
- Tested on past data: the first form of these checks gave no false alarm on 134 past commits of 2 apps. Tests: `tests/test_truth.py`, and a new case in `tests/test_build.py`.

## 2026-12-24: one form for each question
- grill 2.13.0, architecture 2.28.0, new `implementme/asking.md` 1.0.0: a question gives the subject with an example, 2-4 options with what the owner gets and what it costs, a recommendation, and the question in one line. The owner does not understand -> the skill explains with one example and never sends the same text again. Why: in past sessions the owner often had to ask what a question was about.
- Not tested: the skill tests are paused. The owner judges it in the next 5 sessions.

## 2026-12-24: a smaller and safer start for each session
- shipit 2.5.0, `roles.py`: each session starts with `--no-chrome` and with no connection to the editor. Why: the browser tools were used 0 times in past grill and research sessions, and each call pays for their text. You need the browser in one talk -> start Claude Code by hand with `--chrome`.
- `roles.py`: the headless agents do not load `~/.claude/rules/`. Their own instructions hold the rules.
- `roles.py`: the agents of a build use the 5-minute cache too. docs/token-management.md has the measurement.
- `roles.py`: `git push` fails in a headless session, because git gets an address that does not exist. `hooks/agent_guard.py` now also stops the planner and the Learn writer. Before, a script that pushes was not found. A push to a full address is still possible.
- Tests: new cases in `tests/test_roles.py` and `tests/test_hooks.py`.

## 2026-12-24: repairs in the review loop and in quick
- shipit 2.4.1, `rounds.py`: shipit asks a reviewer for a missing proof one time. A new verdict in that second answer now counts. Before, shipit dropped it, but the file of the review had it. A finding of the first answer stays open.
- `rounds.py`, reviewer 1.24.1: the first review of a comment run gets the replies of the implementer. The reviewer must judge them, and nothing gave them before.
- quick 1.6.0, `quick.py`: a build or a fix that says `failing` stops the run. A check with no result runs one more time, and never starts a fix for a file that does not exist. quick-check 2.2.0: the second check gets the result of the fix, so it sees a disputed finding.
- Tests: 7 new cases in `tests/test_build.py`, `tests/test_build_comments.py` and `tests/test_quick.py`. Each one failed on the old scripts.

## 2026-12-24: the scripts read the decisions from docs/decisions.md
- shipit 2.4.0: the apps move their decisions out of plan.md into one table, `docs/decisions.md`. The scripts now read that file, and the "In force" table of plan.md in an app that has not moved. New: `decisions_md.py`. `ahead.py`, `chunk_report.py` (it counts the ADRs of a chunk) and `implementme_md.py` use the new layout. Why: owner decision, 2026-12-24: each fact has one place, because a copy can become false.
- `worktrees.py` `plan_stale`: a decision that a plan names changed on main -> shipit plans the item again. Before, the item was built with the old rule.
- `plan_md.py`, `wave.py`, `build.py`: a checked item that was built in another repo gets the mark `(pr: repo#n)` on its line in plan.md. Before, nothing in the app said where its code is.
- Tests: `tests/test_decisions_md.py`, and new cases in the tests of `ahead`, `automerge`, `build`, `ship` and `wave_git`.

## 2026-12-24: three project files are critical
- shipit 2.3.0, `automerge.py`: an item PR that changes `docs/decisions.md`, `docs/hosting.md` or `docs/outside-systems.md` waits for the owner. A fix in one of these files gets a second review. No app has these files yet. Why: the apps will move their decisions out of plan.md and their hosting facts out of AGENTS.md. A change there waits for the owner today, and the new places must keep that. A PR of only documents still merges alone (`plan_pr.py`), as the owner asked.
- Tests: new cases in `tests/test_automerge.py` and `tests/test_build.py`.

## 2026-12-24: a short command starts shipit
- shipit 2.2.0, `roles.py` `start_command`: the messages of shipit, `ahead.py` and the hook show `shipit` or `irs <skill>` when the Mac has these commands, and the long path when it does not. docs/shipit.md says how to make the two commands. Why: owner: "that is way too long of a command to just run shipit".

## 2026-12-24: the planning window also starts the builds
- shipit 2.1.0: when a planning session ends, `ahead.py --session` starts shipit in a second terminal, if an item can build and no wave runs. It uses the rule of the wave (`find_wave`) on `origin/main`. Before, it started only the next grill, architecture or ready session, so a chunk that became ready did not build when no wave ran. It starts nothing with `approve-plans` on, because a start approves the plans that wait. After `wave-stop`, it starts only when a chunk becomes ready. Why: owner: "you should be able to do both, build if theres any non architecture or grill steps that need to be completed anywhere in the plan that the chunk is marked ready, and then ask me grill questions after for the next chunk".
- ready 2.22.0: the question says that the yes also starts the build.
- A window that is already open keeps the old code. Close it, then run `/irs:shipit`.
- Tests: new cases in `tests/test_ahead.py`. Not tested: the skill tests are paused.

## 2026-12-24: scripts run shipit
- shipit 1.47.2, `wave.py`: a plan with no readable `touch` line stops as `needs you`. Before, such a plan counted as "changes no files", so two items could change the same file at the same time. The parser now also reads `- Touch:`, bold text and `*` lists. `None` and `None.` under Questions now mean the same as `none`.
- `wave.py` is now split by job: `plan_md.py`, `implementme_md.py`, `shell.py`, `sessions.py`, `worktrees.py`, `run_lock.py`, `item_prs.py` and `failure_report.py`. The behavior is the same. CLAUDE.md has the rule: each Python file has one job. Why: owner: "if the wave file is getting long, just break the file up into smaller ones and import".
- quick 1.5.1, `quick.py`: the check session gets the base commit. Before, a loop used the name `base` again, so the prompt said `base reviewer.md`. New test: `tests/test_quick.py`.
- `hooks/agent_guard.py`: the implementer and the reviewer cannot skip a git hook (`--no-verify`, `git commit -n`). The hook also recognizes an agent that runs headless, by its `IRS_ROLE`. Why: the pre-commit hook of the owner looks for secrets.
- reviewer 1.24.0, quick-check 2.1.3, `report-template.md`: the `wording` list is gone. The reviewer does not report a style problem in text at all. False text is still a finding in round 1. In rounds 2 and 3 it is a finding only when a reader can do damage with it. Why: owner: "I think we need to remove the wording entirely. i just need a summary of what the change is, and the proof that it works thats it".
- implementer 1.21.0, reviewer 1.24.0: new JSON fields, so that a script can do the next step. Implementer: `summary` (it opens the PR), `gaps`, a `security` mark on a note, the comment action `proposed`, and `comments` again after a fix. Reviewer: a `type` for each finding, a proof entry of the kind `docs`, and `owner_review` also when round 1 has only docs findings.
- New `build.py`: a script runs the build of one item and the answers to PR comments. Each agent is one `claude -p`. The round decisions are fixed in `rounds.py`. `state.json` has each step that is done, so a stopped run continues at the next step. `result.json` says how a run ended. Before, a Sonnet session did these steps from the text of SKILL.md. Why: owner: "the only non deterministic parts should just be the agents that are in very isolated context pools".
- `build.py`: rules that no text had. `failing` stops with no review and no PR. `done` with open gaps, or with changes that are not committed, goes back one time. `done` with no commit is an error. An agent that was stopped leaves its half-done work on a branch `old/...` and runs again. An issue, a push or a PR that exists is not made again.
- `pr_body.py`: the PR has a summary, the proof and `Closes #`, and `## Learn` only in learn mode. Notes about other code go to the terminal and the report. A security note never goes in the PR.
- `run_report.py`: a script writes the report. `cost.py` also finds the transcript of a headless session.
- `automerge.py`: a PR of only documentation can merge alone after a clean text fix (`clean after round 1 (text fix)`). The script checks the rule again from the commits: only docs findings, nothing disputed, and only plain text changed. An ADR, AGENTS.md or CLAUDE.md in the PR still waits for the owner, and each other rule is the same. Why: owner: "how will just documentation mrs get approved on their own?"
- shipit 2.0.0: no Claude session runs shipit any more. `roles.py shipit` starts the script `ship.py`: a wave, one item or the comments of a PR. `/irs:shipit` typed in Claude Code only shows the command. `wave.py` builds each item with `build.py`, and a build that stopped continues in the next run. `settings.py` has the settings. `wave_report.py` prints the cost, one line per item and the next step for each state. `chunk_report.py` writes the chunk report. It leaves two judgments (merge candidates, lessons) to the daily report review. Ctrl+C one time lets the running agents finish, and two times stops them. SKILL.md is now one page: the command, and where each rule is.
- shipit 2.0.0: `implementme_md.py` compares IMPLEMENTME.md with its template after the planning and before a build. A difference is a warning. Only touch lines that shipit cannot read stop an item.
- Removed with the shipit session: `hooks/fresh_session.py`, the `sleep` rule and the subagent compare in `hooks/agent_guard.py` (`build.py` compares the repo itself), the roles `shipit` and `wave-shipit`, and 8 test cases of the old SKILL.md. Free tests check the same rules now.
- implementme 1.30.1: the reply says that the hook shows the command for a terminal.
- Tests: `tests/test_ship.py` runs the launcher, the wave and the build together with a fake `claude` and `gh`. Not tested: no real session ran with this flow.

## 2026-12-23: an interactive shipit session can start its subagents
- shipit 1.47.1, `hooks/agent_guard.py`: the foreground rule applies only to a headless session (`wave-shipit`). Why: the Agent tool of an interactive session has no `run_in_background` option, so the hook blocked each implementer and reviewer start. In the comment run of content-studio PR #70, the main session then made the edits itself. The `sleep` block stays in both types of session. Tests: new cases in `tests/test_hooks.py`. In a real interactive session, the old hook blocked the implementer; with the new hook both subagents started and reported back.

## 2026-12-22: the advisor is off in each session
- shipit 1.47.0, `roles.py`: `BUILD_ENV` is gone. The headless shipit session no longer sets `CLAUDE_CODE_DISABLE_ADVISOR_TOOL` itself. The owner's user settings now set it for each session, planning too. Each repo drops `advisorModel` from `.claude/settings.json`. Why: owner: "turn off the advisor on every project". Risk: the advisor corrected the plan in 11 of 11 checked planning cases. See `docs/token-management.md`.

## 2026-12-22: question tiers for edge cases and flow
- New file `skills/implementme/tiers.md` 1.0.0: two settings, `edge-cases` and `flow`, each `all`, `key` or `core`. The default is `key` in each repo: no file in `.git` means `key`. Claude picks each gap below the tier, marks it `(edge pick)` or `(flow pick)`, and lists it. Security, money, data loss and choices that are expensive to reverse are asked at each tier. Why: owner: "picking answers for every single one is very exhausting" and "once i make the core security and application decisions, filling in the tinier gaps im not concerned with for the most part".
- grill 2.12.0, architecture 2.27.0: they sort old and new questions with the tiers. A bug path of a state flow is an edge case, so it no longer always gets a question. `flow all` asks about UI details again.
- ready 2.21.0, implementme 1.30.0, implementer 1.20.0, reviewer 1.23.0: a gap below the tier is a pick, not a blocker, a Question or an andon. Without this, the same question came back later.
- shipit 1.46.0: args `edge-cases <tier>` and `flow <tier>`. With no other arg, they build nothing.
- Tests: two new grill cases. Not tested: the skill tests are paused.

## 2026-12-22: the root CLAUDE.md is plan text
- shipit 1.45.0: `plan_pr.py` counts the root CLAUDE.md as plan text, the same as the root AGENTS.md. So `wave.py` merges a docs-only PR that changes it. Before, that one file left the whole PR for the owner. A CLAUDE.md in a subfolder and each SKILL.md still wait: a SKILL.md can be app code. `automerge.py` does not change: an item PR that changes CLAUDE.md still waits for the owner. Why: owner: "I thought i made it clear that documentation only prs should be merged automatically".
- ready 2.20.0: the question names CLAUDE.md when it changed, because the yes is its only review. The plan commit includes it.

## 2026-12-21: the wave reports when each PR waits, and one wave runs for each repo
- shipit 1.44.0: `wave.py` ends when no session runs and only the owner can move the work. Before, it ran until no PR was open, so the Claude session said nothing for hours. It still waits for a plan made ahead that runs, for its own merges and the items that they start, and for GitHub (checks, an update with main, a merge) for at most `WAIT_LIMIT` (20 minutes) with no session; then it reports `wave: paused`. A network pause had no limit before. After the owner's merge, the next `/irs:shipit` updates the other PRs and starts the next items. Why: owner: "I want it to report back to me when the wave has created all of its prs and then stop".
- shipit 1.44.0: one wave for each GitHub repo. `one_wave()` takes an `fcntl.flock` on `~/.claude/shipit/waves/<owner>--<repo>.lock` and gives the descriptor to each session (`pass_fds`). The system frees it when the wave and each session end, also after a crash. Before, `.git/shipit/wave.pid` missed a second clone, two starts at the same moment, and a process id that macOS gave to another program. The message names the repo, folder, start time and the stop command. Why: owner: "if one updates the plan and another is already going then were going to have issues".
- shipit 1.44.0: an item whose line in plan.md changed on main after its planning is planned again (`R/planned-line`). The PR number of an item is saved in `R/pr`, so a later run sees a PR that was merged without its plan.md check (`not checked`) or closed (`PR closed`). Before, only the memory of one run knew it.
- shipit 1.44.0: no Mac notification (`notify()` removed). Owner: "I dont want a mac notification, I just want to look in the terminal when I need to". Each `wave.log` line has the UTC offset: in one run the Mac changed its time zone, and the log was one hour off.
- Tests: the loop tests that merged during a run now run the wave two times. New tests for the end of the run, the plan made ahead, the wait limit, a plan PR whose checks never end, the saved PR, a changed plan line, a second clone, two starts at once and two repos. Not tested: the skill tests are paused. Not proven by a test: two starts at the same moment (the old code also passed that test).

## 2026-12-21: report review 0103-0112
- `cost.py`: the step name of a Bash call leaves out a first `cd <folder>`. Why: in reports 0104 and 0106 to 0112, almost each row of the "Fluff candidates" table shows only the path of the worktree, because the name stops at 70 characters. The session and the daily review cannot see which command gave the long output. 6 of these 8 reports have no fluff judgement, and report 0110 says that no candidate is above 5% when one is at 36%. A `|` in the step name of a Bash call is now `\|`, so it does not break the table row. The tags do not change. New unit tests in `tests/test_cost.py`. quick: no change, because quick does not use `cost.py`.

## 2026-12-20: plan PRs merge without the owner
- ready 2.19.0: after the yes, ready merges the plan PR with the new `shipit/plan_pr.py`. The question says that the yes also merges, and names AGENTS.md when it changed. Why: owner: "I dont every want to have to merge plan prs myself. any documentatioin only mrs should be done automatically".
- shipit 1.43.0: `plan_pr.py` merges a plan PR only when the branch is `plan-chunk-<N>`, each file is plan text (plan.md, `docs/`, a README.md, the root AGENTS.md), the checks pass and `.git/irs-owner-merges` does not exist. It never uses `--admin`. `wave.py` merges a plan PR that is still open at each look (new states `plan merged`, `plan PR, checks run`). It also merges each other open PR of only plan text that is not an item PR and not a draft, for example "Plan: T-57 done" (new states `docs merged`, `docs PR`). `ahead.py --session` merges the plan PR before it asks the owner, then gets the new main, so ready does not start again. `automerge.py` does not change: an item PR that changes an ADR or AGENTS.md still waits for the owner. New unit tests in `tests/test_plan_pr.py`; the loop test of the plan PR now expects the merge by shipit; new loop test for a docs-only PR; new window test with a fake gh that merges. Not tested: the skill tests are paused.

## 2026-12-20: research subagents can run in the background
- `hooks/agent_guard.py`: the foreground rule of shipit 1.30.0 applies only to `irs:implementer` and `irs:reviewer`. Why: the hook blocked a research subagent in a wave session of content-studio, although no build step waits for that subagent. Limit: the hook does not check the general-purpose fallback of the two roles. The rule in `SKILL.md` still covers it. New unit tests in `tests/test_hooks.py`.

## 2026-12-20: the proof shows what the reviewer tried
- shipit 1.42.0: `## Proof` has no "Try it yourself" steps for the owner (replaces the rule of 1.27.0). Each entry says what the reviewer did and saw. Entries with a screenshot come first, and a test result comes last, marked "Only a test" with the reason. Why: owner: "the proof try it yourself section is mean to be you actually trying the change and proving it works to me, ideally with screenshots or code passing as the weakest form of proof".
- shipit reviewer 1.22.0: new `did` field in each proof. A `test` proof needs the reason in `why`. A change behind a page also gets a screenshot when the page shows its effect. Not tested: the skill tests are paused.

## 2026-12-20: Claude picks the UI details
- grill 2.11.0: the brain dump request also names how the app should look. There is no separate UI question. A UI preference in the dump goes in the new plan.md header `## UI preferences`. After that, grill asks no question about a UI detail (layout, navigation, controls, gestures, keys, style, labels). It picks one and marks it `(UI pick)` in the action item. It still asks what the app does, which data it shows or stores, security and data loss. Why: owner: "i trust opus 5.5 to make good sound ui choices, the decisions I really want to be making in the shipit workflow are implementation and design ones".
- architecture 2.26.0, implementme 1.29.0, ready 2.18.0, implementer 1.19.0, reviewer 1.21.0: the same rule, so a UI detail does not stop a plan or a build. Not tested: the skill tests are paused.

## 2026-12-20: shipit opens the next session
- `ahead.py --open` (shipit 1.41.0): at the start of a run, a terminal window opens with the next session of the first draft chunk. `/exit` ends a session, and the next one starts in the same window (grill, architecture, ready, then the next chunk). After ready, the window waits for the merge of the plan PR. One window for each repo. New folder `vscode/`: an extension that splits the VS Code terminal of the run and opens it there. Without the extension, the Terminal app opens. grill 2.10.0, architecture 2.25.0, ready 2.17.0: their last message says it. Why: owner: "instead of me needing to manually open a terminal to start another grill session for instance, shipit should be smart enough to know what comes next in the sequence and open up one for me".

## 2026-12-20: report review 0052-0093
- `checks.py`: a repo counts as "no CI" when no workflow has a `pull_request` or `push` trigger in its `on:` key. A workflow with only `workflow_call`, `workflow_dispatch` or `schedule` starts no check on a PR. A file with no readable `on:` key still counts as CI. Why: report 0074 shows a repo with only reusable workflows. `checks.py` waited 570 s for checks that cannot start, and `wave.py` waits 1200 s in the same case. New unit tests in `tests/test_checks.py`. quick: `quick.py` uses the same function, so such a repo now merges as a repo with no CI does.
- implementme 1.28.0: a test that needs a pushed branch or a PR goes under Questions, and never to the implementer. Why: `hooks/agent_guard.py` blocks `git push` for the implementer. Reports 0072 and 0073 show two builds of one item that stopped with the same andon: IMPLEMENTME.md gave the implementer a workflow test that needs a push. Report 0074 shows that the owner then had to approve the push. quick: no change, because a quick spec has no such test list and its build session is not a subagent.

## 2026-12-20: answer the next questions while shipit builds
Why: owner: "why not just begin to answer other questions that I'm going to have to answer anyway instead of just waiting the whole time". Of 108 past decisions, 78 did not depend on the chunk built before, and 26 needed only its plan.
- New `ahead.py` (shipit 1.40.0): at the start of a run, shipit lists the next 2 draft chunks with the command of their next session, and the owner tasks that can be done now.
- grill 2.9.0, architecture 2.24.0: a session can run while items build. It first gets the newest main and keeps edits that are not committed. An answer that needs unfinished work puts `(rests on T-x: <fact>)` on the item that uses it. A mark can also name a decision, or another repo.
- implementme 1.27.0: the planning session checks each mark against the real code, and asks the user again only when the fact is not true. It also names the files of an open PR that its plan uses, so a change of that PR gives a new plan. The user can answer its questions while that PR is open.
- `wave.py`: a new plan keeps the old one as `IMPLEMENTME.before.md`. Before, the answers of the user were deleted, and the same questions came again.
- `wave.py`: the Mac does not go to sleep while a session runs, and for 15 minutes after it. Why: in a real run on 2026-12-20 with the charger connected, the Mac slept three times, and a build of some minutes took 22.
- ready 2.16.0: `ahead.py --chunk N` blocks on a mark that is not safe. A done chunk is shortened only when its chunk report exists. Before, a run over two chunks could lose the report of the first one. The update of main cannot leave the edits in the stash after a failed pull.

## 2026-12-19: shipit loses no work, and one bad session does not stop a run
Four review agents tried to break shipit 1.38.0, and one ran it on a real test repo. Each fix has a test that failed before. Not tested: a second read of the `auto-merge off` switch before the merge, the time limit of `gh` in `checks.py`, and the lines that say "no test".
- `wave.py` (shipit 1.39.0), no lost work: a local branch is deleted only when a merged PR or main has all its commits. Before, the start of a run deleted each branch whose remote branch was gone, also with commits that were not pushed. A folder with changes or new files of a build stays, also when main changed a file of its plan. A worktree of the owner whose disk is not connected stays known to git.
- `wave.py`, a run that continues: an output of a session that cannot be read, or an error in one look, does not end the run. 10 errors of the script in sequence do, with a notification. A session stops after 2 hours. A plan of a session that ended with an error is not built in the same run. A notification that hangs does not stop the loop. A folder that git cannot make stops only its own item (no test). An ended session on Linux does not block the next run (no test).
- `wave.py`, less waiting: a merge that fails is tried 3 times. shipit asks again when GitHub blocked the merge or the PR has a label. A PR whose checks failed stays with the owner.
- `wave.py`, clear states: items that wait for each other in a circle show as `blocked`. A merged PR that did not check its item shows as `not checked`. A PR of an earlier run stays in the summary.
- `automerge.py`, stricter: test settings (`conftest.py`, `pytest.ini`, `tox.ini`, `setup.cfg`, `noxfile.py`), `justfile`, `bin/`, `.npmrc` and each new file that can run are critical. More calls that delete data count. A line of `.github/shipit-critical.txt` with one space, a tab, a first `./` or a folder now works. A deleted test is not a test of the change. Git settings of the Mac cannot hide a change.
- `roles.py`: a headless session waits 1 hour for a subagent in the background, not 10 minutes. Why: Claude Code stops it at 10 minutes and drops its work.
- ready 2.15.0: a check for owner decisions that would stop a planning session later. Why: all 6 questions in 40 planning sessions were gaps in the plan.
- implementme 1.26.5: it does not delete branches any more, for the same reason.
- implementme 1.26.5, `docs/shipit.md`, README: `/irs:shipit` after `/irs:implementme` needs its own session, and the text now says it. The doc of the states agrees with the code.

## 2026-12-19: merges without the owner are on by default
- `wave.py` (shipit 1.38.0): a proven PR that is not critical merges by itself. The file `.git/irs-owner-merges` (`auto-merge off`) stops that. The file `irs-auto-merge` has no meaning any more. The rules in `automerge.py` did not change, and a repo without `.github/shipit-critical.txt` still never merges alone. Why: owner: "make auto merge on the default".

## 2026-12-19: plan ahead, and merges without the owner (off by default)
- `wave.py` (shipit 1.37.0), implementme 1.26.4: while a PR waits, the item that needs it is planned on the code of that PR. It builds after the merge, from main. main differs from that code in a file that the plan names -> it is planned again. Why: planning is 19% of a chain of items, and it started only after the merge.
- `wave.py`: after each merge, each other open PR of an item gets the newest main. A conflict in the checks of plan.md is solved by the script. Each other conflict is for the owner. Why: two PRs that check items near each other conflict, and the owner clicked Update branch on each PR.
- New `automerge.py`, `wave.py`, reviewer 1.20.0: a PR that is proven and not critical can merge without the owner. Default off: shipit then only says what it would merge. Why: owner: "if you have definitive proof and its not a critical change, then i am comfortable with you merging without my review. the reviewer can judge if i need to review or not". On the 32 item PRs since 2026-12-17, 22 are critical.

## 2026-12-19: shipit runs until the chunk is done
- `wave.py` (shipit 1.36.0): one run continues until no PR is open. An item builds when its own plan is ready, and the next items start by themselves after each merge. At most 4 items run or wait for a merge. A held item keeps its worktree, and is planned again only when main changed a file that its plan names. The script does not use the main folder after its start, so the owner can plan another chunk there. It shows a notification on the Mac for each PR and each item that needs the owner. Two items that add a file to a `migrations` folder do not build at the same time. Why: owner: "let the research dictate". In the night of 2026-12-18, 28-29% of the time of a PR was useful work, and 19 of 20 waves built one item.
- ready 2.14.0, `wave.py`: `/irs:ready` opens a plan PR, and all items of the chunk can start after its merge. The rule that the first item PR carries the plan is gone, with its code. Why: other items waited 7 to 78 minutes for that first PR.
- shipit 1.36.0, reviewer 1.19.0: no second review when the first one found only text defects and the fix changed only text files. One third review is possible. No build from zero by itself. Why: in 43 second reviews, each of the 4 code defects was in a code fix. 5 builds from zero took 54 minutes, and 2 of them ended clean.
- `roles.py`: no advisor in the build session. The planning session keeps it. Why: it corrected the plan in 11 of 11 checked cases. In builds it took 0.9 minutes each, and no finding came from it.
- `wave.py`: four more fixes, each with a test. The PRs of a wave wait for their checks at the same time. A branch such as `plan-chunk-3-backup` does not stop a wave. `- [X]` counts as checked. A ready chunk with no readable item line is not finished.
- `wave.py`, after the review of the PR: a folder with changes that are not committed stays when its PR appears. A `git` or `gh` command that gives no answer for 120 seconds pauses the loop, and the owner gets a notification. A PR that the owner closes does not start a new build in the same run. Two tests no longer leave their sandbox.
- architecture 2.23.1, grill 2.8.1, implementme 1.26.3, retro 1.5.1: the texts name the plan PR and the new review limit.

## 2026-12-19: a wave loses no work
- `wave.py`, `hooks/agent_guard.py` (shipit 1.35.3): eight fixes, each with a test. One wave per repo at a time. A wave keeps a build that has commits and no report, and the folder of a held item from an earlier wave. A build with no branch gets no PR of another branch. An old `report.md` or a deleted worktree folder does not stop a new item. The review record has the folder `irs-reviewer`, so it does not turn on approve-plans. The overlap check reads each file of a `touch` line. After the review of the PR: a process id that the system used again does not stop a wave, the record of a live item of another plan stays, and an old `irs-review` folder does not turn on approve-plans. Why: a bug hunt with a sandbox that runs a whole wave (`tests/test_wave.py`).

## 2026-12-19: a subagent reads its two input files in one call
- `agents/implementer.md`, `agents/reviewer.md`: the first tool call reads the instructions file and the IMPLEMENTME file together. Why: 21 of 53 implementers read only the instructions file first, and paid one more model call for IMPLEMENTME.md. All 54 reviewers already read both together.

## 2026-12-19: the reviewer reads less
- shipit reviewer 1.18.0: round 2 reads the fix diff and its inputs, not the full diff and all the listed files again. A Bash output stays below about 25,000 characters. Why: round 2 looks only at what the fix changed, but four round-2 reviews of content-studio (T-40, T-41, T-52, T-53) each read 220k to 380k tokens from the cache, against 40k to 60k for the small ones. 16 of 54 reviewers got an output that was too long, so it went to a file, and they paid a second call to read it.

## 2026-12-19: lax checks for a page, in one place
- architecture 2.23.0 (`page/instructions.md`): the full pass has no term table, step table and accuracy table. The implementer reads the final page once and corrects what it finds. The diagram gets a close-up only when a label is not readable. Why: owner: "just make every non code check a bit more lax". The reviewer must not report a missing table (reviewer 1.15.0), so the tables had no reader. The two page builds of content-studio T-53 used 20 and 35 model calls in the first implementer, against 10 on average.
- shipit reviewer 1.17.0: one table gives the result of each docs defect in each round. It replaces rules in three places (Docs, Rounds step 4, the README line). The rule is the same. New: the reviewer does not read `page/instructions.md`. Why: 18 of 54 reviewers read it because `read` listed it, but its rules are for the writer.
- shipit implementer 1.18.1: the fix step names the glossary entry, not the term table.
- Old test cases that expect the tables: `architecture/page-accuracy-table`, `architecture/page-term-and-analogy-tables`, `shipit/implementer-fix-new-terms-glossary`. The tests are paused; nobody changed them here.

## 2026-12-19: the hook holds the fresh-session rule
- shipit 1.35.1: the section "Fresh session" is gone. Why: `hooks/fresh_session.py` blocks `/irs:shipit` in a session with earlier work before the model runs, and `hooks/role_session.py` lets the skill start only in its own session. The text asked the model to judge its own context in each run, for a case that cannot reach it. Limit: a computer with the plugin hooks off has no check.

## 2026-12-19: the Start call gives all that build steps 1-3 need
- shipit 1.35.0: the Start call also prints `gh: ok`, the first lines of IMPLEMENTME.md, its plan.md line and its Questions section. shipit never prints the whole file. Why: 30 of 32 sessions made a second call, `cat IMPLEMENTME.md; gh auth status`, before steps 1-3. The whole file then stayed in the context of each later call (13 on average), but only the subagents need it.

## 2026-12-19: each subagent saves its own JSON
- shipit 1.34.0, shipit implementer 1.18.0, shipit reviewer 1.16.0: the prompt gives `out=<R>/<label>.json`. The subagent saves its JSON there, checks it with `python3 -m json.tool`, and replies with one line. shipit reads the files once, when it needs their content. The fix gets `review-1.json` as its findings file and ignores `wording`. Why: the main session typed each JSON again to save it: 85 times in 32 sessions. That is slow output, and the copy was not always word for word. One session saved `"proof":"see message"`, one changed `read` with a script, and two wrote their own scripts to pull the JSON out of a transcript. quick already works this way ("Write this JSON to the output path").

## 2026-12-19: no report work without a reader
- shipit 1.33.0, `report-template.md`: a `wave-item` session replies with two lines only. Why: nobody reads that reply. `wave.py` keeps its last 400 characters, and 32 sessions wrote 315 words each on average.
- shipit 1.33.0: the chat reply has no "Gaps worth a test case" and no skill edits. Why: the report has them (miss_reason, "Skill changes suggested"), and the daily review reads the report, not the chat.
- shipit 1.33.0, `report-template.md`: the Cost section stops before the table "All context items". The full output stays in `R/cost.txt`. Why: that table was 45% of the words of each report, and the daily review reads each report in full.
- shipit 1.33.0, `report-template.md`: the fluff judgement uses only the "Fluff candidates" table, for 3 candidates at most. Why: 32 sessions made 36 extra calls that opened subagent transcripts for it.
- `report-template.md`: the Task line, the finding types and the CI value `none` now agree with `check_report.py` of the reports repo. An open `wording` entry has the type `docs` and the fix `open (wording)`. The "skill versions" row has no shipit version. Why: `add-report.sh` refused 7 of 32 reports once, mostly for the Review findings table and the Task line. The type `wording` is not in `check_report.py`. No session read the shipit version; the plugin commit gives it.

## 2026-12-19: shorter skill text, no rule changed
- shipit 1.35.2: the four results of `checks.py` are on one line, and the subagent list does not say what the subagents load.
- shipit 1.32.1, shipit implementer 1.17.1, shipit reviewer 1.15.1, implementme 1.26.2, architecture 2.22.1 (`page/instructions.md`): the same rules in fewer words. The ASD-STE100 paragraph is one sentence shorter in four files and says "about 20 words". The wave section of shipit names `wave.py`'s docstring for the detail. Each subagent file says itself that `## Learn` is for the owner, so shipit does not repeat it in each prompt. The login rule and the page update section do not repeat text that the reader already has. Why: each agent reads these files in each run, and each model call reads them again.

## 2026-12-19: the skills update by themselves
- shipit 1.32.0, `roles.py`, `wave.py`: the launcher installs the newest skills before it starts a session. A wave does the same, and then continues with the newest `wave.py`. Why: Claude Code updates a plugin only after a session loaded it, and each project has its own installed version. So a merged fix needed two restarts (owner: "i cannot keep updating skills over and over this has to be done automatically").

## 2026-12-19: lax checks for text, and wider waves
- shipit reviewer 1.15.0, shipit 1.31.0: a docs defect is a finding in round 1 only when a reader can do the wrong thing because of it. In round 2 it stops a PR only when following it can do damage. Each other one goes in `wording`. A missing check table is no finding. Why: owner: "just make every non code check a bit more lax". content-studio T-53 was not clean with three text findings and no code finding.
- quick check 2.1.2: leaves the same defects out in both rounds.
- `wave.py`: two items that both change a README.md can build at the same time. Why: all seven feature items of content-studio chunk 2 changed `src/README.md`, so no two of them could run together.
- architecture 2.22.0: plans for wide waves. `after:` is only for a real need, and each feature gets its own file. Why: chunk 2 had 11 items in 9 waves.

## 2026-12-19: no lost time after a subagent ends
- shipit 1.30.0, `hooks/agent_guard.py`: the main session starts each subagent with `run_in_background: false`. The hook blocks a background start and a command that starts with `sleep`, in sessions that wave.py or the launcher starts. Why: the session waited with `sleep 540` for agents that were already done. content-studio T-53 and T-40 and info-collector T-54, T-57 and T-58 lost time this way. A background start also moved the rest of the session from Sonnet to Opus.

## 2026-12-19: a wording defect does not stop a PR
- shipit reviewer 1.14.0: in round 2, a defect that is only wording goes in `wording`, and the verdict can be `clean`. False or misleading text is still a finding.
- shipit 1.29.0, `report-template.md`: the PR body has `## Open wording`, and the report has the finding type `wording`. Why: content-studio T-40 had no open finding in the code, but one 39-word sentence stopped its PR (owner: "thats a crazy thing to hold up on").
- quick check 2.1.1: leaves wording defects out of round 2, because its output has no `wording` key.

## 2026-12-19: four ideas from "The Coding Agent Guide" (ArjanCodes)
- shipit implementer 1.15.0: the implementer uses each changed feature once before it returns `done`, and lists it in `tried`. Why: passing checks do not prove that a feature works. The reviewer's proof comes later, and a failure there uses one of the two review rounds.
- shipit 1.27.0: `## Proof` starts with "Try it yourself": 1-3 steps for the owner.
- quick build 2.1.0: the End-to-end check is the try, so quick does not do it twice.
- shipit implementer 1.16.0: a fix that shows a trap of one app adds one line under `## Gotchas` in the folder's README.md. The next implementer reads that file. Why: the report review improves only the shared skills, so a lesson about one app was lost.
- shipit implementer 1.17.0, shipit 1.28.0, `report-template.md`: the implementer names each problem that it sees outside the task in `notes`. The PR body, the chat reply and the report show them. Why: `notes` stayed in the run's JSON, so the owner did not see them.
- retro 1.5.0: first asks if a lint rule, a test or a hook can catch the miss, before it adds skill text. Why: an agent can miss a rule in text, and each run pays to read it. The daily report review gets the same rule in its own repo.

## 2026-12-19: no proof for documentation
- shipit 1.26.0, shipit reviewer 1.13.0: only a Done-when item that changes code gets a proof. A PR that changes only documentation has no `## Proof` section. Config, CI, deploy and test files count as code. Why: owner: "no need, only actual code changes".

## 2026-12-19: an answered question no longer stops a wave
- shipit 1.25.1, `wave.py`: `none` and `- none` under Questions both mean that no question is open. The "needs you" line shows the text it found there. Why: a session saved the owner's answer and wrote `none`, so the next wave asked for the same answer again (owner: "i already made this decision, why do i have to make it again").
- implementme 1.26.1: says the exact text to write, `- none`.

## 2026-12-19: each PR shows proof that it works
- shipit 1.25.0: the PR body has a `## Proof` section, with a command and its real output for each Done-when item. Comment mode updates the section after a push. Why: owner: "can we add a proof section in the description of every shipit pr that displays the proof of the mr doing what is proposes its doing".
- shipit reviewer 1.12.0: a clean review returns `proof`. It uses the real feature when possible, else the test result ("even if its just a test case result (worst case scenario), thats fine"). Why the reviewer: it did not write the code, and it already runs the checks.
- shipit reviewer 1.12.0, `browser.py` (new): the reviewer proves a page change in headless Chrome, with a screenshot in the PR (`gh --attach`). shipit deletes the local image after the upload (owner: "i just want them to be in the mr description thats all"). It is a Python helper that Bash starts, not an MCP server, so no tool definitions load in each call. It opens localhost only, with an empty profile. Why: owner: "lets give the reviewer a browser".
- quick check 2.1.0: skips the Proof section of `reviewer.md`.

## 2026-12-18: each role loads only what it needs
- shipit 1.24.0, `roles.py` (new), `wave.py`: each headless session starts with the tools and instruction files of its role, with no MCP servers, no skill list and no auto memory. `roles.py` also starts a typed skill with its role's context. Numbers: `docs/token-management.md`, "Context per role". Why: owner: "Let's make sure that they only get the markdown files that are relevant to them. And also the tools too."
- `agents/implementer.md`, `agents/reviewer.md`: `omitClaudeMd: true`. Glob and Grep are gone, and the reviewer has no Write. Why: 114 past runs never used them.
- implementme 1.26.0: IMPLEMENTME.md has a section "Project rules that apply", copied from AGENTS.md and CLAUDE.md. Why: the implementer does not load these files now.
- shipit implementer 1.14.0: rules from the owner's global CLAUDE.md: minimum code, match the style, remove what your change made unused, name old dead code in `notes` and do not delete it. Also: commit, never push.
- shipit reviewer 1.11.0: reads the project rules itself, and reports a break of one and code that the diff made unused.
- shipit 1.24.0: the skill holds the rules to save a report with `add-report.sh` and to never bypass push protection. Why: the headless session does not load the files that held them.
- `hooks/role_session.py` (new): blocks a typed `/irs:` skill in a session that has no role, or another role. The message gives the launcher command. `/irs:quick` is not blocked. Why: only a new session can load less, and a rule in a skill is not a guarantee.
- `hooks/agent_guard.py` (new): blocks `git push` and `gh pr create` or `merge` from the implementer and the reviewer. It also compares the tracked files and HEAD before and after each review. A change blocks the push and the PR of that session, so the run is not clean. Limit: it reads the command text, so it stops mistakes, not every possible command.

## 2026-12-18: a wave with items of other repos only does not need a plan PR
- shipit 1.23.0, ready 2.13.1, `wave.py`: when every item of a wave builds in another repo, `wave.py` builds them and keeps the plan in the local `plan-chunk-N` branch. The next item of this repo carries the plan. The sessions read plan.md and the ADRs from a worktree at the plan branch, because main has the old plan. `wave.py` asks for a plan PR only when no item that is left builds in this repo. Why: chunk 2 of content-studio starts with T-48, which builds in `pipeline-templates`. `wave.py` stopped and asked for a plan PR, but the owner wants the docs in the first item PR.
- New unit tests in `tests/test_wave.py` run `wave.py` on temporary repos with a fake `gh` and a fake `claude`.

## 2026-12-18: the retro is optional; the daily report review replaces it
- shipit 1.22.0, retro 1.4.2, `wave.py`: a wave builds a `not clean` item again when the plugin commit differs from the one in its `report.md`. It does not do this for an andon, or when the worktree has work that is newer than the report. Why: the owner does not run `/irs:retro` anymore, because a daily job reads each report. The wave gave only the retro as the next step, so a not-clean item stayed stuck.
- shipit 1.22.0: a re-run keeps the old commits in a branch `old/t-<n>-<sha>` before `git reset --hard`, and stops when tracked files have uncommitted changes. The report never suggests a fix by hand and then `/irs:shipit`. Why: a report gave that advice, and the re-run removes the fix.
- `wave.py`: the failure report has the Facts rows and the plan.md line of the template, and is sent a second time when `add-report.sh` refuses it. Why: the script now checks the format, and it refuses a bad format once.

## 2026-12-18: a crashed wave session gets a report
- shipit 1.21.0, `wave.py`: a planning session that writes no IMPLEMENTME.md, or a build session that writes no `report.md`, gets a short failure report in `R/wave-failure.md`. `wave.py` saves it with `~/Projects/shipit-reports/add-report.sh`, if that script exists. The file is not `report.md`, because the next wave skips an item that has one. Why: the owner does not run `/irs:retro` anymore and trusts the daily report review, but a crashed session left no report to review.
- shipit 1.21.0: the Next table has a row for the state `failed`. Why: `wave.py` gave this state, but the table had no text for it.

## 2026-12-18: true facts and whole sentences on a page (retro of content-creation-info-collector T-49)
- shipit reviewer 1.10.0: a finding that says something does not exist, or suggests such text, needs a search of the repo first. Why: the reviewer suggested "no test as proof", but `test_failed_save_is_atomic` was the proof. The false text blocked the PR in round 2.
- shipit implementer 1.13.0: a fix checks each fact that it adds against the code, the test or the ADR. Why: a new glossary entry said that the app uses `yt-dlp`, but an ADR had dropped it.
- shipit implementer 1.13.0: before a commit, read each changed sentence in full. Why: two edits by script left broken sentences, and one of them blocked the PR.
- implementme 1.25.0: a live check lists each result, both forms of a blocked call, and "any other result -> andon". Why: a blocked call gave `curl: (7)`, the file listed only `curl: (28)`, and the implementer chose the text itself.
- architecture 2.21.0 (`page/instructions.md`): search the page for other statements of a corrected fact, look at a close-up of each label near a line, and read the Decisions and What changed sections for terms. Why: the first build missed four errors of these types.
- New cases: `shipit/reviewer-names-real-proof`, `shipit/implementer-fix-checks-new-fact`, `shipit/implementer-reads-changed-sentences`, `implementme/live-check-all-results`, `architecture/page-corrects-every-mention`, `architecture/page-label-close-up`, `architecture/page-terms-in-decisions`.

## 2026-12-18: report review 0001-0051
- `cost.py`: a subagent JSON file with text after the JSON no longer stops `cost.py`. It reads the first JSON value and ignores the rest. Why: 5 reports (0026, 0030, 0031, 0037, 0042) show `cost.py` fail on notes after the JSON. Each orchestrator then moved or changed a file that must stay word for word. New unit test `tests/test_cost.py`.
- shipit 1.18.0, `cost.py`: `cost.py` also takes an agent id in place of a transcript path (`impl-1=<agentId>`). It finds `agent-<agentId>.jsonl` under `~/.claude/projects`. The Report section says to use it when the Agent result has no `output_file`. Why: 7 reports (0027, 0028, 0035, 0038, 0040, 0041, 0045) have no Cost section, because the orchestrator had no transcript path. Report 0029 found the transcript by agent id in the session's `subagents/` folder. Limit: that file layout comes from one report, and the unit tests use a temporary folder.
- shipit 1.19.0, retro 1.4.1: comment-mode run k keeps all its files in `R/comments-<k>/`, and the orchestrator takes `T-<n>` from the PR title and records the start time. The comments file is `comments.json` in that folder. retro reads that folder for a comment-mode run. Why: 7 reports (0005, 0007, 0011, 0047, 0048, 0050, 0051) show a later run of an item with no place for its files. Each orchestrator made its own names (`impl-3.json`, `report-2.md`, `comments-run-1/`, `run-1/`), and two used a wrong folder first (0047, 0050). Reports 0048, 0050 and 0051 have no start time.
- shipit 1.20.0: build step 7 skips the `T-<n>: done` commit when nothing changed. Why: with a `plan:` line and an untracked IMPLEMENTME.md, step 7 changes no tracked file (reports 0016, 0017, 0034). `git commit` then exits 1, and the `&&` chain of the stage stops before the push. Report 0034 used `--allow-empty` to continue.
- shipit implementer 1.12.0: the check before return (Build step 4) walks each shortcut that Approach names and finds its `shortcut:` comment. Why: reports 0041 (F-1) and 0045 (F-1) each needed a second review round for missing `shortcut:` comments; both miss_reasons say that the implementer had no check for them. quick: a spec has no Approach, so the line finds nothing to walk there, and `check.md` already skips `shortcut:` comments.
- implementme 1.24.0: for a new file in a numbered series (for example a migration), implementme greps the tests for the current last number and puts a test that pins it in `touch`. Why: a new migration broke a test that holds the head revision, and the caller grep cannot find it, because a new file has no callers. Report 0022 stopped with an andon and no PR, and 0023 built the item again. Reports 0014 and 0042 changed the same test outside `touch`.

## 2026-12-18: stale text after a code move, exact quotes, reports with no JSON
- shipit 1.17.0: a subagent report with no valid JSON -> ask the same subagent once. Comment mode passes only the issue and comments files, with no advice on a comment. Why: in content-studio T-5 (PR #21), the implementer's report was the word "placeholder". The orchestrator also told it to put a rule in `AGENTS.md`, against an owner decision in the issue.
- shipit implementer 1.11.0: after a code move or rename, `git grep` the old path and name, and correct each false statement in the same commit, also outside `touch`. Quote an owner comment word for word. Why: in the same run, two files still named the old place, and an ADR changed the owner's words inside quotation marks.
- shipit reviewer 1.9.0: those corrections are not out of scope.
- New cases: `implementer-move-fixes-stale-text`, `implementer-quote-word-for-word`, `report-not-json`, `comment-mode-passes-files-only`.

## 2026-12-17: a chunk can have up to 10 items
- ready 2.13.0, grill 2.8.0, architecture 2.20.0, `plan-template.md`, `chunk-report-template.md`, README, docs/shipit.md: a chunk now has 2-10 action items, not 2-5. The skills propose a split only for more than 10 items, or for a plan the user cannot review in about one hour. Why: owner: "remove the limit of 5 items in a chunk. make it 10". Chunk 10 of info-collector had 6 items.

## 2026-12-17: the `review` flag is now `approve-plans`
- shipit 1.16.0, implementme 1.23.0, ready 2.12.1, learn.md 1.2.1, `wave.py`: the flag `review on|off` is now `approve-plans on|off`. Its file is `<git-common-dir>/irs-approve-plans`. The old file `irs-review` still counts as on. The wave state `review` is now `approve plan`, and the `wave.py` JSON key `review_on` is now `approve_plans`. The shipit term table and docs/shipit.md say that the reviewer agent runs in all cases. Why: owner asked if `review: off` turns off the reviewer agent. The name did not say that the flag is about the owner's approval of each IMPLEMENTME.md.

## 2026-12-17: no plan PR; the plan rides in the first item PR
- ready 2.12.0, shipit 1.15.0, implementme 1.22.0, architecture 2.19.1, grill 2.7.2, `wave.py`: `/irs:ready` commits the plan to a local `plan-chunk-N` branch and opens no PR. Until main has that plan, `wave.py` builds only the wave's first item of this repo, from that branch, so its PR carries the plan; each other item waits one wave. A test showed that two PRs that both carry the plan conflict in plan.md. With no item of this repo in the wave, `wave.py` stops and asks for a plan PR. Why: owner: "I don't like the part of shipment where I have so many PRs open for just updating my decisions and documentation. Can I not just include those in the same PR as the change itself?"

## 2026-12-17: a page shows the planned waves
- architecture 2.19.0, ready 2.11.0, new `skills/shipit/waves_html.py`: before the user confirms the waves, the skill writes `docs/waves.html`. The page has one column per wave and one row per chunk. It marks tasks with fake data, tasks of draft chunks, owner tasks and tasks with no `after:` mark. It warns about a task that waits for the chunk above only because it has no mark, two tasks in one wave on one folder, and marks that never resolve. The model adds notes in plain words. `/irs:ready` draws it again and commits it in the plan PR. Why: owner: "Can we make a rule within ShipIt that we need a separate MD file ... so that when the plan is created, I can evaluate it using some sort of a visual representation because that was very helpful to me ... Let's actually do HTML".

## 2026-12-16: an andon goes to the not-clean step
- shipit 1.14.2: build step 5 sends an andon to step 8 (not clean: no PR), not to step 7 (clean: opens a PR). Why: step 8 already names the andon case, so step 5 had the wrong number.

## 2026-12-16: the shipit skill files are quick to read
- shipit 1.14.1, shipit implementer 1.10.1, shipit reviewer 1.8.1: layout only, no rule changed. Long lines with many rules are now short bullets, grouped under headings. SKILL.md starts with an overview and a term table, and wave step 4 has a table of states. Step numbers, section names, commands and fixed sentences are the same. Why: owner: "In order for me to apply my own intuition to the tools, I need to be able to read them and understand them quickly".

## 2026-12-16: backups are in Google Cloud Storage
- architecture 2.18.1: the list of decisions in the `pipeline-templates` README says "backup storage", not "B2 call budget". Why: the backups moved from Backblaze B2 to Google Cloud Storage.

## 2026-12-16: Claude decides when the architecture page needs an update
- shipit implementer 1.10.0, shipit reviewer 1.8.0, implementme 1.21.1, page/instructions.md: no page check before every commit. The implementer decides if a commit changes the architecture, and only then updates the page. The reviewer reports only a page statement that the diff makes false, not a missing update. Why: owner: "shipit archtecture should not be after every commit. just after every architecture changing commit which claude will use at its disgretion".

## 2026-12-15: quick reuses shipit's rules
- quick 1.5.0, quick-build 2.0.0, quick-check 2.0.0, quick.py: the build session gets shipit's `implementer.md` + `build.md`, the check session gets shipit's `reviewer.md` + `check.md`. quick.py joins them into `rules-build.md` and `rules-check.md` in the run dir. `build.md` and `check.md` keep only the map (spec = IMPLEMENTME.md) and the overrides: no touch list, the build picks gaps itself, no style or structure findings, the stop list, the quick output JSON. Why: owner: "I hope quick reuses the work and decisions I made in shipit. quick should really just be a mini shipit". Owner chose to keep the check session. A shipit rule change (for example the login rule) now applies to quick too.
- quick-check 2.0.0: a static API key or personal access token, when the approved spec names a different login method -> verdict `risk`.
- quick-build, quick-check: skip shipit's architecture page rule. Why: quick's page session writes the page after the last check, so the check would report a missing page each time.

## 2026-12-15: quick: a failed architecture page blocks the merge
- quick 1.4.0, quick.py: the PR waits for the owner when the page session writes no page or an incomplete page. The reason names the problem. Before, the PR merged without the page. Why: owner said yes to "must a failed architecture page stop the automatic merge in `/irs:quick`?". The status site shows this page for each app, so a missing page must not pass unseen.

## 2026-12-15: the architecture page changes with the code
- architecture 2.18.0, page/instructions.md, page/templates/README.md, grill 2.7.1 (plan-template), implementme 1.21.0, shipit implementer 1.9.0, shipit reviewer 1.7.0: each PR that changes the architecture updates `docs/architecture/` before its commit. Before, only the last item of a `rework` chunk updated the page. That item stays and checks the whole page. Why: owner: "before commits, if it changes the architecture, the architecture.html file is updated every time. no job needed to check for it, we can rely on the skill".
- page/instructions.md: new section "Update with the change": a small update with no check tables.

## 2026-12-15: the folder-docs check is gone
- quick-build 1.0.1, quick-page 1.0.1: the README rules no longer name the CI check `folder-docs`. The rules stay the same. Why: the app repos removed that check to use fewer CI minutes.

## 2026-12-14: quick writes an architecture page at the end
- quick 1.3.0, quick-page 1.0.0 (new), quick.py: after the last check, a fresh `claude -p` session (sonnet, $5 cap) writes `docs/architecture/` (page and D2 diagram, no video) for the final code. It follows `skills/architecture/page/instructions.md`, with the spec's Decisions in place of ADRs and no chunks. The page goes in the same PR. Why: owner: "make sure the quick skill makes an architecture html file at the end like shipit does per chunk. this architecture file will just be when the entire project completes, and no video required".
- quick.py blocks the merge when the page commit changes a file outside `docs/architecture/`, `docs/README.md` and `AGENTS.md`. Why: no check session reads that commit. A page that fails or is incomplete does not block the merge (Claude choice): the tool itself works.
- quick Start checks for `d2` and tells the owner to run `brew install d2`. Why: the page session cannot ask, and `build.sh` needs `d2`.

## 2026-12-14: login rule: no static API key when another login exists
- architecture 2.17.0, research 1.9.0, implementme 1.20.0, shipit implementer 1.8.0, shipit reviewer 1.6.0, quick 1.2.0, quick spec-template: new login rule. A service offers a login that is not a static API key or personal access token (OAuth, OIDC or workload identity, or its own CLI or app login) -> use that login, whatever the setup work. A static key only when the service has no other login, with the reason recorded. It applies to app code, CI, deploys and scripts. Why: owner: "when there is a non api token option for authentication to always do that regardless of the amount of setup work."
- implementme: never pick a static key to avoid a login step. The login step goes under Questions, and the owner does it before /irs:shipit. The implementer stops (andon) on a static key with no reason. The reviewer reports it as a finding.

## 2026-12-14: approved stop list items merge by themselves
- quick 1.1.0, quick.py: a stop list item that the owner approves in the talk no longer sets `automerge: no`. The PR merges by itself when the check is clean, the code has no stop list item beyond the approved list (verdict `risk`), and CI passes. `automerge: no` now means only "the owner wants to read the PR". Why: owner: "only stop items should wait for my approval. other items should merge automatically." The owner approves each item one by one before the build, so a second approval at the PR added only wait time.
- Limit: code for an approved item (for example a login) now merges with no human read. The check session is the only reader.

## 2026-12-12: read the deployment decisions first
- architecture 2.16.0: the Running check reads `ianrosenr/pipeline-templates` README.md first. It uses the decisions there and does not ask them again. A need the shared chart cannot meet becomes a chart change in homelab. Why: info-collector wrote its own Postgres files and missed a setting; the B2 cap ran out each day. Owner: deployments must reuse decisions already made.
- research 1.8.0: a hosting, deployment, database or backup question also reads that README and treats each entry as a Decision.

## 2026-12-11: quick flow for small tools
- quick 1.0.0 (new), quick-build 1.0.0, quick-check 1.0.0, quick.py: `/irs:quick` asks only architecture and logistics questions and a fixed security and cost stop list. It writes `docs/quick/<slug>.md`. `quick.py` then runs fresh `claude -p` sessions: build, check, at most one fix and a second check. It opens one PR and merges it when the spec says `automerge: yes`, the check is clean and CI passes. Why: owner wants small tools built fast, with no review, "as long as there is no security risk or cost risk". The full flow stays for important work.
- Owner choices (2026-12-11): one PR per tool, not waves; auto-merge in this flow only; the standard stop list (token cost not included); name `/irs:quick`.
- quick.py starts each headless session lean: no MCP servers, no skills, 6 built-in tools, rules in the system prompt (`--append-system-prompt-file`), a budget cap per session, a 5-minute cache, no auto memory, shorter Bash output. Details and sources: `docs/token-management.md`, "Quick sessions". Why: owner asked for the most token-efficient session handling.
- Limits: no skill test cases yet. The build uses the repo's main folder, so the owner must not edit files there during a build.

## 2026-12-10: ready points to shipit waves
- ready 2.10.0: the "Next" line after the plan PR says `/clear`, then `/irs:shipit`, which builds the chunk in waves. It also says that `/irs:shipit review on` gives more control: each IMPLEMENTME.md waits for the user. Before, it said `/irs:implementme`. Why: owner keeps review off and builds in waves.

## 2026-12-10: ready pulls main first
- ready 2.9.0: new `## Start` step. Before the checks, ready brings local main up to date with `git pull --ff-only`. It stashes the sessions' uncommitted plan edits first and restores them after. A conflict or a failed pull stops the run. Why: in info-collector, PR #82 ("Plan: chunk 6 done") was merged on GitHub, and `/irs:ready chunk 7` found local main 1 commit behind. Only implementme pulled main before.

## 2026-12-10: chunk done with its last item
- shipit 1.14.0: build step 7 sets `status: done` on each ready chunk whose `T-<n>` items are all checked, in the same commit that checks the item. Before, only `/irs:ready` set it, so a finished chunk stayed `ready` until the next plan PR. `/irs:ready` still shortens a done chunk, and it still sets `done` as a fallback. Why: owner, "it should be done with checking the last thing off in the plan" (info-collector chunk 6, 2026-12-10).
- Limit: the last two items of a chunk can build in one wave. Then neither PR sees all items checked. The next build in that repo, or the next `/irs:ready`, sets `done`.
- shipit 1.14.0, wave.py: a chunk report is also needed for a `status: done` chunk whose item lines are still full (` | done: ` in a line). A shortened done chunk is not asked for, so old chunks with no report stay quiet. Limit: `/irs:ready` before the wave shortens the chunk, and its report is not asked for.
- Tests: unit tests in `tests/test_wave.py` for a done chunk with full lines, a shortened done chunk, and a done chunk out of the wave. New case `shipit/chunk-done-on-last-item`.

## 2026-12-10: retro T-47: no wait for a repo with no CI
- shipit 1.13.0, checks.py: a checkout with no `.github/workflows/*.yml` file returns at once with `checks: none (repo has no CI)`. wave.py shows it as state `PR, no CI`, and the reply tells the owner to read the diff before the merge. Why: T-47 (homelab, no CI) waited 570 s in shipit and 1200 s in wave.py for checks that never start; the real work took about 3 min.
- Tests: unit tests in `tests/test_checks.py` for `has_ci` and the new line. New case `shipit/no-ci-no-wait`.

## 2026-12-09: waves build items of other repos
- shipit 1.12.0, wave.py: an item with `(repo: <name>)` is no longer a note. wave.py builds it in the clone `../<name>`, in the worktree `<name>-worktrees/<this repo>-T-<n>` from `origin/main`. It never runs checkout or pull in that clone. The issue, PR and run dir are in that repo. No clone -> state `no clone` with the clone command. Why: the owner wants the wave to build homelab items too (info-collector T-47, 2026-12-09).
- shipit 1.12.0, wave.py: an item whose PR in the other repo is merged counts as done, so its dependents build in the same wave. Each build in this repo gets `wave-item tick T-<n>` and checks that line too. Two PRs that check the same line make the same edit, so git merges them with no conflict. No PR here carries the tick -> state `merged in <repo>`, and the owner checks it by hand or waits. Why: owner choice, "no extra PR to merge".
- shipit 1.12.0: build step 7 finds the plan from the IMPLEMENTME.md `plan:` line, not from a file test. The PR body sentence "plan.md is in <owner/repo>. ..." is fixed: wave.py finds the PR by it, with the title `T-<n>:`. Why: homelab has its own `PLAN.md`, macOS file names ignore case, and several apps can use the same T-number in homelab.
- implementme 1.19.0, template: arg `plan=<path>`, in all modes, reads plan.md at that path and writes `plan: <owner/repo>` under `issue:`. A re-run keeps that line. wave.py gives the headless session `--add-dir <this repo>`, so it can read plan.md and the ADRs. The `needs you` and `review` lines give the full command with `plan=`.
- Unit tests: `tests/test_wave.py` checks the tick list and that a repo item is in the wave. Limit: the `no clone` path and the PR search call `gh`, so they have no unit test.

## 2026-12-08: retro T-46: wait for CI checks
- shipit 1.11.0, wave.py, new `checks.py`: after `gh pr create`, build step 7 runs `checks.py <n>`, and wave.py waits for each PR's checks (20 min max). A failed check gives the state `PR, CI failed` with the check name and link, and Next says to re-run it, then merge or retro. The report gets a `CI checks` fact. `checks.py` polls `gh pr checks` and uses no model tokens. Why: the T-46 wave reported "PR" for info-collector PR #70, but a flaky timing test had failed CI, and the owner found it.
- shipit 1.11.0: build step 2 writes the issue number with a Python one-liner in the same Bash call as `gh issue create`. Why: GNU `sed -i` failed on macOS in T-46 and cost one extra call.
- New cases `shipit/wait-for-ci-checks`, `shipit/issue-number-python`; new unit tests `tests/test_checks.py`.

## 2026-12-08: waves: auto-approve and parallel items
- shipit 1.10.0: `/irs:shipit` with no IMPLEMENTME.md runs `wave.py` (wave mode). A wave = each unchecked item of a ready chunk whose `after:` items are checked on main. Each item gets a git worktree and two fresh `claude -p` sessions (`/irs:implementme T-n wave`, then `/irs:shipit`), with `--permission-mode auto` and no limit on parallel items. Why: the owner rarely changed an IMPLEMENTME.md, and from merge to the next PR took 6-15 min of owner steps per item (info-collector PRs #17-#64), while agents took 1-5 min (owner, 2026-12-08).
- shipit 1.10.0: `review on|off` flag (`<git-common-dir>/irs-review`). Off (default): the `/irs:ready` yes approves the items. On: each new IMPLEMENTME.md waits for the owner. Why: the owner wants auto-approve by default and a setting that forces approval.
- shipit 1.10.0, retro 1.4.0: the run dir moves to `$(git rev-parse --git-common-dir)/shipit/T-<n>`. Why: a worktree's own git dir is deleted with the worktree, and /irs:retro needs the run data.
- shipit 1.10.0, ready 2.8.0: an item PR checks off only its own line. Wave mode writes the chunk report; `/irs:ready` sets `status: done`. Why: parallel PRs cannot know which one merges last.
- implementme 1.18.0: arg `wave`: no AskUserQuestion; gaps, splits and owner steps go under Questions, and wave.py stops the item. Never edits plan.md. Precondition 2 blocks only on a PR for this item or an item it needs, and a worktree skips precondition 1.
- architecture 2.15.0, grill 2.7.0, ready 2.8.0: items get `(after: T-a, T-b)` or `(after: none)`; no mark = after the item above. A blank line separates item lines. Why: a test showed git merges checkbox edits on adjacent lines with a conflict, and with one blank line between them without one. ready checks the marks and flags two unlinked items that change the same function, table or migration chain. Why: two parallel migrations `0003` pass CI alone and break main together (info-collector T-5 report shows the migration-number test).
- shipit 1.10.0: the report takes the repo name from `gh repo view`, never from the folder name. Why: a wave item runs in a folder named `T-<n>`, and the report copies in `~/Projects/shipit-reports` use the repo name.
- shipit 1.10.0: a fixed Start call finds the mode and the review and learn flags with `[ -f ]` tests, and it always exits 0. learn.md is read only when needed. Why: the first call ran `ls` on files that do not exist, and Claude Code showed it as an error on each run (owner, 2026-12-08).
- Models are set in each skill, so no step depends on the session's default model: grill, architecture, ready, implementme, retro on Opus; research, shipit (build, comment and wave mode, and the headless shipit session) on Sonnet; the research subagent of grill and architecture on Sonnet (research 1.7.0, ready 2.8.0, implementme 1.18.0, shipit 1.10.0, retro 1.4.0, grill 2.7.0, architecture 2.15.0). Implementer (Sonnet) and reviewer (Opus) do not change. Why: owner choice, 2026-12-08. A test showed that skill frontmatter `model:` also applies in a headless `claude -p` session.
- wave.py: headless implementme sessions run with `FORCE_PROMPT_CACHING_5M=1` (5-minute prompt cache, write 1.25x instead of 2x). Not for the headless shipit session, which can wait longer than 5 minutes on a subagent. The setting is not in the Claude Code docs; `docs/token-management.md` says how to check it. Why: cache writes were about 50% of the T-19 implementme cost.
- New `docs/token-management.md`: models per step, how the cache works here, the 5-minute setting, and ideas not built (shared first reads with `--fork-session`, smaller fixes).
- Token fixes (wave.py, shipit 1.10.0, implementme 1.18.0, learn.md 1.1.0, chunk report template): the wave summary records each headless session's cost, calls, minutes and cache lifetime; implementme reads plan.md with Read, gets its version and the learn flag in its first Bash call; learn.md tests the flag with `[ -e ]`; an item that needs the owner keeps its draft, and implementme in its worktree asks the questions instead of planning again. Why: the T-19 implementme session made 3 extra calls (persisted output, version lookup) and showed an `ls` error.
- Learn mode (learn.md 1.2.0, grill 2.7.0, architecture 2.15.0, implementme 1.18.0, shipit 1.10.0): grill and architecture read the flag and add up to 3 short notes to each question that uses a tech or term the owner may not know. Wave mode with review off writes no `## Learn` section in IMPLEMENTME.md or the PR body; wave.py starts each build with `/irs:shipit wave-item`. Why: the owner wants to learn where the decisions are made, and does not read IMPLEMENTME.md or review the PR text before a wave builds (owner, 2026-12-08).
- New guide `docs/shipit.md`: how to set up a repo for shipit and use wave, build and comment mode. Why: the owner will release the plugin.
- wave.py: a heading that is not a chunk heading (for example `### Later`) ends the chunk, and `owner task` matches in any case (`Owner task: ...`). Why: a simulation on a real plan put `### Later` items in the last chunk and built owner tasks.
- New `skills/shipit/wave.py` and `tests/test_wave.py` (free: `uv run --with pytest pytest tests/test_wave.py`).

## 2026-12-08: one reader, explain more
- architecture 2.14.0: `page/templates/README.md` now says "explained for a junior software engineer". It said "someone who has never written code", which did not match the page reader rule. Why: info-collector T-42 review finding F-1.
- architecture 2.14.0, research 1.6.0: the reader rule adds "When unsure whether a term needs an explanation, explain it." Why: the owner wants the junior engineer reader used everywhere, with a tendency to explain too much (owner, 2026-12-08).

## 2026-12-08: fresh session for shipit; one Bash call per job
- shipit 1.9.0, implementme 1.17.0, README: `/irs:shipit` runs only in a fresh session. It stops with "Run `/clear`" when the conversation has earlier work. The implementme reply and the shipit "Next" line now say `/clear` first. Why: in 33 measured runs the first shipit call had a median context of 83k tokens, against 48k for implementme, and each later call reads it again.
- New plugin hook `hooks/fresh_session.py` (`hooks/hooks.json`, event `UserPromptSubmit`): it blocks `/irs:shipit` and `/shipit` when the session transcript has an assistant message, and shows "Run /clear". Why: the rule in the skill text depends on the model; the hook does not. The skill rule stays as a backup for runs without plugin hooks (`--bare`).
- shipit 1.9.0: the orchestrator does each stage (steps 1-3, step 7, the report data) in one Bash call and sends independent tool calls in one reply. Why: a median run made 13 model calls, and about 5 are necessary.
- implementme 1.17.0: preconditions 1 and 2, the branch list and `cat plan.md` run in one Bash call. Why: a median run made 13 model calls on Opus.
- shipit/implementer 1.7.0, shipit/reviewer 1.5.0: one job, one Bash call. The implementer puts all edits of a step in one script that counts each old text before it writes, and runs the checks in the same call. The reviewer runs all checks in one call and all caller greps in one call. Why: in 47 implementer runs a check call came directly after a different check call 49 times (reviewer: 22 in 46 runs). Source: Philipp Schmid, "How Foundational Models Became Superhuman in Bash".

## 2026-12-07: retro of info-collector T-43 and T-5 planning
- implementme 1.16.0: a defensive form that the Approach names (for example `.get` for a key that can be missing) gets a Done-when line with an input that lacks it. Case: info-collector T-43 asked for `ref.get("type")` with no test; the implementer wrote `ref["type"]`, and review round 2 was needed. Case `implementme/defensive-form-test`.
- implementme 1.16.0: after it records a gap answer in plan.md, implementme re-reads the `done:` text of this item and the later items in the chunk and fixes each one the change makes wrong. Case: T-43 made the parser skip 2 self-replies, but T-5 still said "give all 11 posts" (9 are stored). Case `implementme/fix-done-text-after-new-item`.
- implementme 1.16.0: new precondition 5: each file the line item names must be on main; else stop with "Merge PR #n first.". Case: T-5 needs `timeline-until.json`, which was only in open PR #58 (not a `t-*` branch, so precondition 2 passed). Case `implementme/named-file-not-on-main`.
- architecture 2.13.0, ready 2.7.0: a file a session makes outside plan.md, `docs/adr/` and `docs/` (for example a saved fixture) goes in the plan PR with a line in its folder's README.md, never in a side PR. Case: the chunk 4 session put `timeline-until.json` in side PR #58 without a `tests/README.md` line, and the `folder-docs` check blocked it. Case `ready/session-fixture-in-plan-pr`.
- shipit 1.8.1: step 7 removes IMPLEMENTME.md with `git rm` only if it is tracked, else with `rm` (implementme never commits it). Case: every run hit a failing `git rm`. Case `shipit/rm-untracked-implementme`.

## 2026-12-07: a smaller plan.md for implementme
- architecture 2.12.0, grill 2.6.0 (`plan-template.md`), ready 2.5.0, implementme 1.14.0, shipit/implementer 1.6.2, README: the decision Log moves from plan.md to `docs/decisions-log.md`. plan.md keeps the decision map, the In force table and the `test_cmd` line. An In force row states the full rule. architecture moves the `### Log` of an old plan.md; ready blocks while it is still there and commits the new file. implementme reads the ADR of each decision that applies and never the Log. Why: /irs:implementme reads plan.md in full for each item and re-reads it on each of about 15 model calls. In info-collector the Log was 14.5k of 46.6k characters (31%), and the ADRs hold the same facts. Vision and Users stay in the read (they are 4% of the file).
- ready 2.6.0 (`plan-template.md`): on "Mark chunk N ready", ready shortens each chunk with `status: done` to its header, its description and one `- [x] T-n: <short name>` line per action item. The change is in the plan PR, so the owner reviews it. Why: in info-collector the 3 done chunks were 10k of 46.6k characters (21%) and this part grows with each chunk. Not in shipit: its chunk report needs the full item text, and a PR comment can still change the last item.
- implementme 1.15.0, README: implementme reads many files in one tool call (docs together, code together, greps together) and skips an imported `AGENTS.md`, the same rules as shipit/implementer 1.6.1. README: run `/clear` before each `/irs:implementme` and `/irs:shipit`. Why: an implementme session made about 15 model calls and read 1.09M cached tokens per item, the largest part of an item's cost; 9 of 10 shipit runs started on top of the implementme session.

## 2026-12-07: chunks sized for bigger items
- grill 2.5.0, architecture 2.11.0, ready 2.4.0 (`plan-template.md`, README): a chunk is one capability the user can see or check, and it can join related subjects. Size: 2-5 feature-sized action items (owner tasks not counted), so its plan PR can be reviewed in one sitting. A one-item chunk is merged into a related chunk next to it, except a decision chunk, a new-repo chunk or the first release. The "one subject, no 'and'" rule and "In doubt, split" are gone; in doubt between too small and right, merge. ready proposes the merge or the split. An old plan.md also gets the new `Chunk =` line. Case: with one feature per item, info-collector chunks 4, 6, 8 and 9 have one item each, and each still needs an architecture session, a ready check and a plan PR. Owner: "keep it reasomable so i can review it properly".
- implementme 1.13.0 (`plan-template.md`): an action item aims for 200 or fewer changed lines and splits only above about 400 (was: split at about 300). Research: the Cisco/SmartBear review study finds fewer defects above 200 lines and almost none above 400; agent success drops as changes grow (solved tasks median 368 changed lines, unsolved 766). Own data: a code item costs about 300k cache read plus 2-3k per line, so merging two 50-line items saves about 35%.
- grill 2.5.0, architecture 2.11.0, ready 2.4.0: a chunk's plan PR (plan.md and ADRs) must be reviewable in about one hour (the review-session limit in the Cisco study). ready proposes a split when it is not.
- shipit 1.8.0: when an item closes its chunk, shipit writes `chunk-<N>.md` from `chunk-report-template.md`: items, plan PR size, decisions, per-item size, rounds, findings and cost, a size check and lessons. The 2-5 items range is a judgment, not a measured value; chunk reports give the data to tune it.

## 2026-12-07: fixed report template and cost breakdown
- shipit 1.7.0: `R/report.md` follows `report-template.md`: fixed headings in a fixed order (Facts, Task, Outcome, Steps, Change size, Review findings, Deviations from the skill, Cost, Time, Skill changes suggested, Next). New facts: item type, plugin commit, skill versions, agent types, review rounds, andons, owner steps, change size, finding type, run time. Case: 16 reports in `~/Projects/shipit-reports/` used about 30 different headings, so agents could not compare them.
- shipit 1.7.0: new `cost.py` replaces the jq token command. Per agent: calls, start prompt, tokens, minutes. Then where the cache read went: start prompt, needed reads and edits, checks and git, fluff candidates (reread, unlisted read, error, long output), own replies. Then each fluff candidate with its carried tokens; the orchestrator marks each one keep (why) or cut (skill change). Step sizes come from exact usage growth between calls; images are counted by pixels. Case: info-collector T-33 review 1 read a saved 18k-token tool output that later calls carried 362k times. Owner: "removing the fluff while still giving everything the agents need to be great is the key".
- shipit 1.7.0: step 1 records the start time and copies IMPLEMENTME.md to R.
- implementer 1.6.1: read `AGENTS.md` only when the repo's CLAUDE.md does not import it with `@AGENTS.md`. Claude Code loads an imported AGENTS.md into every agent's start prompt (info-collector: 772 tokens), so a second read pays for it twice.
- shipit 1.7.0: `cost.py` also splits the start prompt into parts (system prompt text, tool definitions, each CLAUDE.md or AGENTS.md file, skill list, deferred tool list, small parts). It lists every context item in order, Claude Code's own mid-run messages included (tag `harness`). Case: the T-35 implementer start prompt was 23k of tool definitions out of 29k; MCP server instructions (2.4k) and an agent list (1.6k) arrived after call 1.

## 2026-12-07: bring old plan.md rules up to date
- grill 2.4.0, architecture 2.10.0: when they write action items, an old plan.md gets the template's `Action item =` line and `Architecture page:` rule in its `## Chunks` header, and the user is told. Case: info-collector plan.md still says "Two things -> two items", so the next chunk would split features again.

## 2026-12-07: architecture page without video, reworked only for larger changes
- architecture 2.9.0: the architecture page has no video. `page/instructions.md` drops the Video section, the narration checks and the video Done-when items. `page/templates/` drops `video/`; `build.sh` builds only the SVG (needs only `brew install d2`). An older `video/` folder or `architecture.mp4` is deleted by the next page item. Item name: "Architecture page and diagram for chunk N". Case: info-collector T-30 and T-33 each read 8-10M cached tokens in shipit, 10-20x a code item, mostly diagram and video fix loops. Owner picked "Drop the video".
- grill 2.3.0 (`plan-template.md`), architecture 2.9.0, ready 2.3.0: each chunk has a line `Architecture page: rework` or `Architecture page: skip: <why>`, set by /irs:architecture chunk N with the user. Rework only for a larger change: a component added or removed, a hop added or changed, or a new trust boundary. Only a rework chunk ends with the page item. ready checks the line and proposes rework when a skip chunk makes a larger change. Owner: "drop video but keep the architecture updated per chunk. in the plan.md, it should specify if that chunk should rework the index.html architecture file"; "only on larger changes it should impact it".
- reviewer 1.4.1: generated files to skip are svg and lock files (no mp4).
- Test cases `architecture/page-accuracy-table` and `architecture/page-term-and-analogy-tables`: narration parts removed; the analogy case now has a step with no analogy on the page.

## 2026-12-07: shipit subagents with fewer tools
- shipit 1.6.0: implementer and reviewer run as plugin agents `irs:implementer` and `irs:reviewer` (`agents/`), with only Read, Edit, Write, Bash, Glob and Grep (reviewer: no Edit). A general-purpose subagent loads every tool definition and starts at 28.6k tokens; an agent with three tools started at 9.0k (measured 2026-12-07 with a one-word prompt). In info-collector T-35, each subagent wrote about 29k tokens to cache before it read a file. A run starts 2-4 subagents. Fallback: general-purpose, noted in the report.

## 2026-12-07: one line item per feature
- grill 2.2.0, architecture 2.8.0, ready 2.2.0, implementme 1.12.0: an action item is one feature end to end, not one change. Split only when the PR is hard to review: about 300+ changed lines (tests counted; fixtures, lock files and generated files not), or two independent parts of the code. Never split one feature into a store item and a return item. `plan-template.md` holds the rule. grill drops "in doubt, split". ready and implementme propose a merge when two items finish one feature. Case: info-collector T-34 (store `title`, `url`, `media_url`, `published_at`) and T-35 (return them) were one feature in two runs, plus plan PR #36. T-35 added 15 src lines; its shipit run alone wrote 90k tokens to cache. Owner: "it just feels like its a bit slow and token heavy to write pretty basic functions".
- implementme 1.12.0: IMPLEMENTME.md may be about 80 lines (was 60), because items are bigger.

## 2026-12-07: retro T-33, diagram render check and test claims
- shipit 1.5.2: the orchestrator saves each subagent's JSON word for word; it never shortens, rewrites or summarizes it. Case: info-collector T-33 F-6. The orchestrator saved a shortened `impl-1.json` without the implementer's `checked` list, and review 1 reported the tables as missing. No case: the orchestrator step needs live subagents to test.
- architecture 2.7.0: `page/instructions.md` Diagram: render the SVG to PNG and open it with Read, not "check it in a browser" (a subagent has no browser). A line through a box or a label is a defect, container borders included. A change that moves a box redoes the check on a new render. Case `architecture/page-diagram-png-check` (T-33 F-4: arrow 14 crossed the owner shape; F-9: the F-4 fix put a container border through the arrow 13 label).
- architecture 2.7.0: `page/instructions.md` Accuracy: a claim about what a test proves names the test and matches its asserts; a manual check in an ADR is called a manual check. Case `architecture/page-test-claims-match-asserts` (T-33 F-2, F-3: the page said tests prove a parse error and use `/etc/passwd`; both came from the manual check in ADR 0033).
- implementme 1.11.0: an architecture page item lists the tests of each described part under `read`, so the page's claims about tests come from them.

## 2026-12-06: design a stored shape from its inputs
- architecture 2.6.0: "Check each" -> Data: before a decision fixes a table, file format or API shape, list every input the plan puts into it (all chunks), open a real sample or the docs, and let the user pick store or drop for each field. Record the picks in the ADR. A later chunk with a new input runs the check before its first item. Case: info-collector chunk 2 fixed `items` without a real feed; chunk 3 then added D-37, D-38 and a second migration within two days, before one real item was stored. Owner: "having such a large drift so quickly".

## 2026-12-06: stored data is output
- grill 2.1.0, architecture 2.5.0: new rule "Stored data is output". Each field the service stores is returned by its own API or used by its own later code, through an action item. The API follows the service's job, never a named caller: callers pick what they need, and config joins services. Both skills write action items, so both get the rule. Owner: "a mircoservice is just responsible for something and doesnt need to know more"; "make sure the coupling is logical, and not engineered in a poor way". Case: info-collector D-37 stored `title`, `url` and `media_url` "for chunks 9 and 10 and for the owner", but no action item gave them to the owner. Owner: "catching it in ready is good but not needing to catch it most of the time because instructions are clear is better"; "I want grill and architecture to both be able to write the line items".
- architecture 2.5.0: `adr-template.md` Consequences gains a required `exposed by:` line (this service's endpoint or later code and its T-n, or `n/a`).
- ready 2.1.0: check 9: each ADR has an `exposed by:` line and its T-n exist; stored data that the API does not return and the service does not use is a blocker. Backstop only.
- grill 2.1.0, architecture 2.5.0: the rule also covers outside data: list the fields a feed or API response gives; a field the plan drops for good -> ask. Case: info-collector stores no publish date for a feed entry, and dedup (D-29) never reads the entry again.
- implementme 1.10.0: `## Read (as little as possible)` becomes `## Read`: purpose first, then code. Save tokens on code, never on purpose. Owner: "the token maximization is still important, but not at the expense of not understanding the purpose because it wont read more files".
- implementme 1.10.0: new section "Check the whole picture", before Choose and Write. It reads Vision, Users and the later chunks that use the item. It checks three gaps: a Vision part with no item, an outside field dropped for good, stored data that the service's API does not return and its own code does not use. Each gap -> ask the user at once (AskUserQuestion) and update plan.md, before the write. Case: info-collector T-34. The owner found both gaps (no API item for `title`/`url`/`media_url`, no publish date), not the skill. Owner: "the agent writing it needs to have a very clear understanding of the overall picture of what the repo is trying to accomplish. it can always pause and ask questions before finishing the write".

## 2026-12-06: retro T-30, architecture page checks
- architecture 2.4.0: `page/instructions.md`. An arrow label has 6 words or fewer after its number; the detail goes in the hop lines. A line through a label is a defect: shorten the label or move a box. Case `architecture/page-short-arrow-labels` (info-collector T-30 F-4: arrow 3 struck through the long label of arrow 13, and four D2 layout changes did not fix it).
- architecture 2.4.0: Checks gain an accuracy table: narration acronyms spelled with spaces, video box names equal diagram labels, glossary in alphabetical order, no analogy claims a "not checked" fact, no false earlier-chunk text. Case `architecture/page-accuracy-table` (T-30 F-2, F-3, F-5, F-6, F-7; review 2 miss reasons: "No check that narration spells every acronym letter by letter", "No check that video labels match diagram labels"). Owner: "you pick whats best".
- shipit 1.5.1: the orchestrator adds no other instructions to a subagent prompt. In T-30 an added "do not commit plan.md" line made the fix implementer commit nothing. No case: the orchestrator prompt needs live subagents to test.

## 2026-12-06: architecture video has no length limit
- architecture 2.3.0: `page/instructions.md` drops the 1-3 minute video limit. The video is as long as the steps need; cut repeated words, never steps. The template page caption drops "About 1 minute". Owner (info-collector T-30): "you can make the video longer than 3 minutes"; "remove the about 1 minute".

## 2026-12-04: learn mode
- learn 1.0.0 (new, `skills/implementme/learn.md`): a sticky learn mode. `learn on|off` creates or deletes `.git/irs-learn`. While on, a `## Learn` section gets max 5 notes, one per library, tool or tech pattern: what it is, what the change uses it for, how it works, why it was chosen, what to watch in review. The reader is the junior engineer from research 1.5.0; no syntax or basics. No notes on tech the owner knows: FastAPI. Owner: "it actually tells me the purpose of the libraries and what they are doing. I know how to code, I can read the code fine"; owner picked the sticky flag over a per-run arg; "dont include fastapi learning in there. I am pretty familiar with it".
- implementme 1.9.0: reads learn.md; takes `learn on|off`; learn mode on -> IMPLEMENTME.md gets `## Learn` (not counted in the 60-line limit). Reply starts with the learn mode line. Template gains an optional `## Learn`.
- shipit 1.5.0: reads learn.md; takes `learn on|off`; learn mode on -> the build-mode PR body gets `## Learn`, written from the diff with `file:line`. Tells the implementer and reviewer to ignore IMPLEMENTME's `## Learn`. Report starts with the learn mode line.

## 2026-12-04: retro T-28, CI checks before commit
- implementer 1.6.0: before every commit, run the linter's auto-fix on the changed files (Python: `ruff format`, `ruff check --fix`), then each check CI runs (lint, format check, typecheck, `test_cmd`) quietly: last line on a pass, full errors on a fail. Case `shipit/implementer-runs-ci-checks` (info-collector T-28: CI `ruff format --check` failed on one blank line; shipit ran only pytest). Owner: "ruff checking and mypy should be a very low token output check. you really jsut need the bottom line from each check".
- reviewer 1.4.0: runs the CI lint, format and typecheck commands with `test_cmd`; a fail is a finding.

## 2026-12-04: skill tests paused
- Skill tests paused (owner): "I never want them ran". `tests/run.py` exits at start. CI `skill-tests` still runs no cases and passes. Writing cases is still fine; nothing runs them.
- retro 1.3.0: still adds a test case per gap, but does not run tests or wait for CI.

## 2026-12-04: research 1.5.0, a junior engineer reads the findings
- research 1.5.0: new section "The reader: a junior software engineer", the same reader as `architecture/page/instructions.md`. Each acronym, platform, tool and infrastructure term is explained in plain words at first use. Basics every junior knows (HTTP, JSON, API, CLI, SQL, database, git) are not explained. A final check finds unexplained terms. The findings block can be ~25 lines. Case `research/junior-reader-plain-terms`. Owner: "I dont udnerstand the research... I am a junior engineer"; "temrs every junior engineer knows do not neede to be explained".

## 2026-12-04: retro T-27, platform task gaps
- implementme 1.8.0: a step that needs owner input (type a secret, log in, click) goes under Questions; the implementer is a subagent and cannot ask. Case `implementme/owner-input-to-questions` (T-27 andon).
- implementme 1.8.0: an item that adds a new runtime to a live system gets a pre-merge live test in a scratch namespace that removes all it made, CRDs and webhooks included; not possible -> Questions names the risk. Case `implementme/live-test-new-runtime` (T-27 test `Cluster` failed after merge: AppArmor).
- implementer 1.5.0: a shortcut with no line that can hold its comment (encrypted or generated file) -> the comment goes in the nearest plain `touch` file that describes it. Case `shipit/implementer-shortcut-no-code-line` (T-27 F-1).
- shipit 1.4.0: plan.md in another repo -> shipit does not edit it; the PR body and report say to check the item there after the after-merge checks pass. Case `shipit/plan-in-other-repo`.

## 2026-12-03: retro T-3, page checks and lighter shipit
- implementme 1.7.0: an architecture page item reads every file on each walk-through's path, other repos included (shared deploy workflow, the cluster's app manifest), before it writes a walk-through. Approach lists each walk-through as numbered steps, each with its file. Case `implementme/page-reads-deploy-path` (T-3 F-1, F-2).
- architecture 2.2.0: `page/instructions.md` gets a Checks section: a term table and a step analogy table in the implementer's `checked`; a blank cell is a defect. Case `architecture/page-term-and-analogy-tables` (T-3 F-3, F-4).
- implementer 1.4.0: a Done-when check that finds a gap in a `touch` file -> fix it; never return `done` with a known gap. Fix mode redoes the check of each Done-when item the changed lines fall under. Trusts IMPLEMENTME facts; batches reads; runs a slow build once. Case `shipit/implementer-fix-new-terms-glossary` (T-3 F-5).
- reviewer 1.3.0: reads the diff, the IMPLEMENTME lists and the callers of each changed symbol, not every touched file in full; a whole file only for a file-wide rule; skips generated files. Round 2 checks only `git diff <fix_base>...HEAD`.
- shipit 1.3.0: records `fix_base` before fix mode and passes it to reviewer round 2. Owner goal: "shipit needs to be lightweight and good enough where there is barely a difference in usage".
- CI `skill-tests` disabled for now (owner): the job runs no cases and passes, so the required check still reports. Owner: "These test cases are not doing anything."
- Removed case `architecture/first-session-chunks` (owner decision): it failed on chunk questions that named features not in the sources.
- grill 2.0.1, ready 2.0.1, research 1.4.1, retro 1.2.1 (and the skills above): `disable-model-invocation: true`; irs skills run only when the user types them. grill and architecture still start research by file path.

## 2026-12-03: implementme 1.6.0, quote the line item
- implementme 1.6.0: IMPLEMENTME.md quotes the plan.md line item word for word under the `issue:` line. User: "I want this going forward for all implementme docs".

## 2026-12-03: shipit token table
- architecture 2.1.0: first session checks each chunk name for one subject (no "and", no "setup" chunk). Each new repo gets its own chunk (create it, then its first grill + architecture), placed after the chunks it depends on.
- retro 1.2.0: test runs happen once, in CI on a ready PR, not also locally. Each run costs plan usage.
- tests/run.py (not a skill): judge stays on Opus (Sonnet judged template text literally); `claude -p` loads no user settings (`--setting-sources project`); the agent gets only the tools skills use; the judge gets no tools. Measured fixed prompt per call: agent ~26k -> ~11k tokens, judge ~26k -> ~3k.
- implementer 1.3.0 (retro T-10): comments mode updates a recorded decision (plan.md Log line, line item, ADR) in the same commit when a comment contradicts it, and quotes the comment. Case `shipit/implementer-comment-changes-decision`.
- shipit 1.2.0: `R/report.md` gets a token table per subagent run (input, cache write, output, cache read) from the subagent transcripts. Chat and PR body stay without it.

## 2026-12-03: plugin tracks main
- `.claude-plugin/plugin.json` has no `version`: installs track the latest commit on main. Repos set `"autoUpdate": true` on the `irskills` marketplace. Skill files keep their own versions.

## 2026-12-03: plugin irs 2.0.0, plan by sessions per chunk
- grill 2.0.0: first session (no plan.md) answers every header but Chunks (Vision, Users, Hosting, Growth, Non-goals, Done so far) and saves the cleaned-up brain dump (grammar only) in `docs/brain-dump.md`; writes no chunks. `chunk N` session: brain dump about the chunk, research offered, questions until each step is clear, then the chunk's action items, only from the user's words; ticks `Grill session`.
- architecture 2.0.0: first session (plan.md has no chunks) settles how many chunks and what each one at its core will figure out and build (header + description, no step-by-step detail; gaps go to the chunk's own sessions), with `Grill session` + `Architecture session` items; the first release is a chunk. Chunk session needs the grill ticked first; `## Decisions` is always a mermaid decision map + In force table + Log, all updated per decision; research goes to `docs/research.md`; ticks `Architecture session`.
- Template: headers Vision, Users, Hosting, Growth, Non-goals, Done so far, Research (link to docs/research.md), Decisions (map + table + log), Chunks. Dropped `## First release` (now a chunk), `## Open questions` (now Questions per chunk), and per-chunk `goal`/`needs`/`to figure out`/`user wants` (description + checklist instead).
- ready 2.0.0: blocks unless both session items are ticked and the chunk's Questions are empty; commits docs/research.md and docs/brain-dump.md too.
- research 1.4.0: reads the 2.0 headers; run directly, findings go to `docs/research.md`; at most 4 options per question (the losing alternatives count), counted before returning.
- implementme 1.5.0: skips session items; reads the chunk's description.
- grill 2.0.0 + architecture 2.0.0: new `## What a chunk is` section (same text in both). Each skill has two parts: `## First time` and `## Not first time` (chunk N, no arg, `<feature>` in grill, `T-n` in architecture), each with its own Done.
- Cases: `grill/chunks-focused` -> `grill/first-session-no-chunks`; new `grill/chunk-session-action-items`, `architecture/first-session-chunks`; `grill/questions-only-gaps` and `architecture/asks-dump-first` updated.
- Rebase on 1.5.0 (#17 + STE), kept from #17: decide or discuss (architecture), use agreed services (architecture Defaults), growth asked one part per message (grill), chunk size examples (the first release stays one chunk) + description never adds (architecture first time), skeleton first + decision chunk ends in PRs (architecture action items), `docs/research.md` listed in `docs/README.md`. New: first-time architecture settles how many repos (`| repo: <name>` on a chunk header); a thing the user wants or decides becomes an action item in the chunk where it fits. Dropped from #17: `## Idea`, `### Later`, `To decide:`, `needs:`, `user wants:` lines, seeding a new repo's plan. Every file keeps the STE Writing section. Case `architecture/decide-or-discuss` moved to the 2.0 layout.

## 2026-12-03: plugin irs 1.5.0, ASD-STE100 output
- architecture 1.6.0, grill 1.5.0, implementme 1.4.0, ready 1.2.0, research 1.3.0, retro 1.1.0, shipit 1.1.0, shipit/implementer 1.2.0, shipit/reviewer 1.2.0: new `## Writing (ASD-STE100)` section. All output (chat, reports, files) uses ASD-STE100 Simplified Technical English. Code, paths, frontmatter, quoted user words and template formats do not change.
- CLAUDE.md: same rule for work in this repo.

## 2026-12-02: plugin irs 1.4.0, light plan.md, decide or discuss
- grill 1.4.0: plan.md kept light: `## Idea` (core + Who, How it flows, Hosting, Growth, First release, Non-goals), `## Done so far` (with `### Decisions`), detailed first-release chunks (what + why, `To decide:`, checklist), later chunks one line each under `### Later`. Wishes filed under the chunk they concern; detail explains, never adds features; "and" never joins two parts in a chunk name; growth gaps asked one per message. Template + README updated.
- architecture 1.5.0: decide or discuss: no D-n/ADR unless the user explicitly says it's decided; otherwise ask. `user wants` filed under the chunk it concerns. Services and repos settled for the whole app in chunk 1, chunks re-aligned (tagged `repo:`) and the new order confirmed. Seeding a new repo's plan.md and copied ADRs when work moves there. Research findings go to `docs/research.md`.
- research 1.2.0: findings go to `docs/research.md`, not plan.md; reads context from `## Idea`.
- tests: new `architecture/decide-or-discuss`; `grill/chunks-focused` checks the new layout.

## 2026-11-28: plugin irs 1.3.0, focused chunks
- grill 1.3.0: a chunk = one focused subject (component, integration or decision) that one /irs:architecture session settles and ~2-6 line items build; size check per chunk (goal names one subject, at most one research question + one architecture subject), else split. New `## First release` section lists the chunks that together make the first walking skeleton (was: chunk 1 = the whole skeleton). Template + README updated.
- grill: an answer with "for now"/"later" counts as answered (later part -> future chunk or E-n); blank must-cover parts asked first. Fixes `grill/questions-only-gaps`, which failed on 1.2.1 too.
- New case: `grill/chunks-focused`.

## 2026-11-26: plugin irs 1.2.0, statechart for stateful flows
- architecture 1.4.0: a stateful flow -> pstack's statechart skill, a copy in each repo's `.claude/skills/statechart/` (added by /new-repo with `gh skill install`; `gh skill update --all` in the repo pulls pstack's latest); user decides each bug path; agreed rules = `R-n` in the ADR; the flow's line items end with `(rules: ADR NNNN R-n)`.
- implementme 1.3.0: a tagged item gets a Done-when test per rule (reviewer already checks every Done-when item has a test).

## 2026-11-26: plugin irs 1.1.1, model per role
- grill 1.2.1, architecture 1.3.1: `model: opus`.
- shipit 1.0.3: implementer `model: sonnet`, reviewer `model: opus`.

## 2026-11-24: plugin irs 1.1.0, brain dump first
- grill 1.2.0: every session (new idea, chunk N, new feature) opens with one open ask for the user's brain dump and waits; written to plan.md in their words; questions then cover only gaps, vague parts or contradictions, built on what they said. New `<feature>` arg (or no arg with nothing needing grill) adds a new chunk.
- architecture 1.3.0: first message asks what the user already has in mind for the build (tech wanted/avoided, constraints, worries); research suggestion and options shaped by it; firm choices confirmed and recorded as D-n + ADR, not re-asked.
- New cases: `grill/new-idea-asks-dump-first`, `grill/questions-only-gaps`, `architecture/asks-dump-first`.

## 2026-11-24: plugin irs 1.0.2, research answers any question
- research 1.1.0: researches what it's given. Idea check (does this exist, what to use instead of building, verdict) or "how is this usually done": 2-4 tried-and-tested approaches judged against plan.md's size and Growth, with a recommendation, growth path and sources. Returns a findings block when called by another skill; appends to plan.md `## Research` when run directly.
- architecture 1.2.0: first question of every session: research before we start? (suggested topic from the chunk; yes / no / something else). Findings feed the options and ADRs. More only on "research it".
- grill 1.1.0: research only when the user says "research it".
- research: fit to the app's size beats popularity (most write-ups describe large teams). Every option sourced (dismissed ones too); looks in framework docs and security guides before saying "no source"; several questions = one block with nested sub-questions and a fit-together line.
- Growth has four parts: now, next year, maximum potential, how fast (grill asks all four; plan template). research and architecture pick the simplest option that fits now AND can reach the maximum faster than the app could grow there; each option shows its path to the maximum and switch time.
- research: called by another skill with incomplete Growth -> states the size it assumed; `context` line covers now, next year, maximum and speed. Background-jobs fixture moved to the four-part Growth.
- New case: `research/fast-growth-database` (2/2 runs pass). Its first runs found: missing switch times on some options (now a pre-return self-check) and a correct recommendation whose reasons didn't name growth speed (now the recommendation states why it's safe if growth hits the maximum within the stated time).
- New case: `research/whole-chunk-small-app` (found 2 gaps on the first runs: an unsourced option, a single-option answer; fixed in the skill).
- New case: `research/standard-background-jobs-small-app`.

## 2026-11-24: plugin irs 1.0.1, branch hygiene
- implementme 1.2.1: before each item, `git fetch --prune` and delete local branches whose remote was deleted by a merge (never ones without an upstream).
- shipit 1.0.2: PR body note that `Closes #I` closes the issue and the merge deletes the branch (repo auto-delete; new-repo sets it, ADR 0056).

## 2026-11-24: plugin irs 1.0.0
- The repo is a Claude Code plugin (`irs`, marketplace `irskills`). Commands are now `/irs:<skill>`; every skill's text uses the prefixed names. Patch bumps: grill 1.0.2, research 1.0.1, shipit 1.0.1, implementer 1.1.1, reviewer 1.1.1, retro 1.0.1.
- Removed `scripts/link-skills.sh` (symlinks would duplicate the plugin's commands); use `claude --plugin-dir` for live edits.

## 2026-11-24: ADRs + architecture page, diagram and video
- architecture 1.1.0: an ADR per decision (`docs/adr/NNNN-slug.md`, template `adr-template.md`: options with pros/cons, decision, why, consequences); every chunk ends with an "Architecture page, diagram and video" line item; large line items can get their own `/architecture T-n` + page item. Page kit in `page/`: instructions (assume the reader knows nothing: every acronym spelled out, one analogy family, step by step) and templates (index.html, D2 diagram, Manim + Kokoro narrated video, build.sh).
- Audience: a junior software engineer (was: no coding knowledge). Every numbered step states how the hop works: transport, auth, payload, sync/async, failure, why. Diagram arrows carry the protocol.
- Page adapts to any screen (width and text scale, diagram and video fit the window, click to zoom). Video template has `link()` (edge-to-edge arrows) and `fit()` (scale to frame) because Manim has no layout engine; rule: render a still frame and inspect it before the full build.
- ready 1.1.0: checks the page item is last and every decision has an ADR; commits `docs/adr/` in the plan PR.
- implementme 1.2.0: page items read the page instructions, copy its Done when, copy templates the first time.
- grill 1.0.1: plan template shows the page item and ADR note.
- New case: `ready/missing-page-and-adr`.

## 2026-11-24: lazy senior dev rules
- implementme 1.1.0: rewritten around the smallest complete change: approach ladder (skip, reuse, stdlib, installed dep, one-liner, minimal code), find every caller first, fix root cause once in shared code, no unneeded abstractions, named shortcuts. Template gains `## Approach`. Reply ends with what was skipped + risks.
- implementer 1.1.0: `shortcut:` comments for Approach shortcuts; moved code keeps error handling and validation.
- reviewer 1.1.0: over-building (unneeded abstraction, option, duplicate code) is a finding; checks shortcut comments.
- New cases: `implementme/root-fix-and-callers`, `shipit/reviewer-unneeded-wrapper`.

## 2026-11-24: plan-driven flow, all skills 1.0.0
- Replaced everything with one flow: grill, research, architecture, ready, implementme, shipit (+ implementer, reviewer), retro.
- Removed: explain, spec, the config dials, the multi-agent shipit workflow, ship docs, the old eval harness, the flag-complete plugin.
- New test runner `tests/run.py` (live runs, no cached inputs). Seed case: `shipit/reviewer-missing-name-check`.
