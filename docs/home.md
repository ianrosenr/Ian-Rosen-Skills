# shipit home

One window where you can always talk to a lead agent about all your repos, and in a separate chat about each item that waits for you. The idea is from [Infinitary](https://github.com/infinitary-labs/infinitary-apps). shipit still does the building and the reviews.

## Open it
Go to `http://127.0.0.1:4747`. The app starts by itself when you log in to your Mac, and starts again after a crash. You need no terminal.

Set it up one time in a terminal:
```
irs home
```
- It shows each repo with a `plan.md` in the folder above your repo. Another folder: `irs home ~/Projects`. It remembers the folder.
- To add a repo with no `plan.md`, or one in another folder, write its folder on a new line of `~/.claude/shipit/repos.txt`. Then run `irs home stop` and `irs home`: the app reads the list at its start. shipit cannot build in a repo with no `plan.md`, but you can open chats there.
- You can close the terminal after that. `launchd`, the program of macOS that starts background jobs, keeps the app on.
- Your browser stays logged in for one year. A new browser: press **Let this browser in**, then **Allow** in the dialog of your Mac.
- `irs home stop` stops the app, and it does not start at the login any more. A run of shipit goes on, and each chat continues at the next start.
- The app starts again by itself for a new version of the skills, but only when no chat and no run works.
- Docker serves the page at `http://127.0.0.1:4747` (image `shipit-dash`, built again only when a file of the page changed, `home/container/`). The app on the Mac gives the data on port 4749, because a container cannot use your Claude login. The app opens Docker Desktop when it does not run. No Docker -> the app serves the page itself, on port 4749.
- You need Claude Code, `gh` (logged in) and Python 3.12 or later. Codex is optional.

## The window
| Part | What it does |
|---|---|
| List on the left | What waits for you, what works, what can start, your chats, your repos with **Build** and **Stop** |
| Lead agent in the middle | Always there. Ask it what happens. Tell it to start or stop shipit, to ask for a change in a PR, or to open a work chat. Press `/` to go to its text box |
| Item on the right | Opens when you click an item: its facts, its buttons and its own chat. `Esc` closes it |

What an item shows:
| It waits because | Buttons |
|---|---|
| A PR needs your review | **Merge** (it asks one more time), **Read the code**, **Ask for a change**: your words go on the PR as a review, and the agents correct it |
| An agent has questions | **Answer the questions**: the planning agent asks them in the chat and writes the answers in the plan of the item |
| Only you can do the task | The steps, with their links and commands. The chat goes through them with you |
| A build stopped | The reason, and **Run shipit again** |

## An item that agents work on
Click an item under "Working" to see what the agents do on it now. The pane only shows facts: it has no button that changes the build, and no chat.
- It shows the step now, when the step started, what the item must do, the link of the PR, and the newest actions of the agents. It reads them again every 3 seconds.
- "Your comments on PR ..." opens too. There you see the start of the run, because shipit does not write the start of each step.
- The item now waits for you -> its card opens in the same place. It ended in another way -> the pane shows the new state.
- The actions come from the files that Claude Code keeps for each session (`~/.claude/projects/`). shipit itself writes no live text.
- You see the names of programs and files, and the sentences that an agent writes. You do not see full commands, search words or output, because they can hold a secret. The app also hides text that looks like a key, but it cannot know each form of a secret.

## Work chats
Ask the lead agent for work that is not in a plan, for example "correct the text of the login page in app". It opens a work chat, which starts at once.
- The chat shows in the list on the left and opens on the right. It is under "Working" while its agent works, and under "Chats" when the agent stops or asks you something. This is so for each separate chat. Write in it at any time. **Stop** stops what it does now. **End chat** closes it and takes it off the list.
- It has its own folder and branch: `<repo>-worktrees/work-<title>-<number>`, made from the newest main of GitHub. It is a git worktree, a second folder of the same repo. Your main folder and your uncommitted changes stay as they are.
- It changes the code, runs the tests and opens a PR. No reviewer agent of shipit reads this PR, so read it yourself. Then merge it on GitHub.
- The folder stays after **End chat**, so no work is lost. To remove it after the merge, run this in the main folder: `git worktree remove ../<repo>-worktrees/<name>`.

## Clear context
A long conversation makes each answer of the lead agent slower and costs more of your plan. Press **Clear context** at the top of the lead chat, then **Yes, clear it**.
- The lead agent stops, and forgets the conversation. It gets the state of your repos again with your next message.
- The window hides the old messages. They stay in `~/.claude/shipit/home/chats/lead-<number>.jsonl`.
- The other chats, and the runs of shipit, go on.

## How "Waiting on you" works
The app reads the list again every 3 seconds, and asks GitHub once a minute. An item leaves the list by itself:
| Item | It leaves when |
|---|---|
| A PR | It is merged or closed on GitHub |
| A task that only you can do | Its box is checked (`- [x]`) in `plan.md` on the main branch. **Done** does that for you |
| Questions, or a build that stopped | The next run of shipit does not need you for it |

To take an item off yourself, open it, press **Done**, then **Yes, wipe its chat**.
- Its chats close and leave the window. Their old messages stay in a file in `~/.claude/shipit/home/chats/`.
- A task that only you can do: the app also checks its box in `plan.md`. It opens a small PR that changes only that, waits for the checks, and merges it. You approve nothing. It cannot merge -> the item comes back, and the lead chat gives the reason.
- You can also say "this is done" in the chat of the task or in the lead chat. The agent then starts the same step, and the chat stays.
- A PR stays open. A PR or a question comes back when a newer run still needs you.
- A mistake? Press the item under "Checked off by you" to put it back. Its chat starts from zero.

## When a build starts by itself
The app starts shipit about one minute after an item can build: after a merge, a finished task, a new ready chunk, or your answers to the questions of an item. You press nothing.

It does not start a build when:
- you pressed **Stop** in that repo. **Build** turns the automatic starts on again;
- `approve-plans` is on, because a start approves each plan that waits;
- you closed a PR of an item, because shipit then builds the item again. You do not want the item -> remove it from `plan.md`;
- 4 PRs of items wait for you, which is the limit of shipit;
- the last automatic start was for the same main and the same items. So a run that cannot build an item does not repeat.

"Can start" in the list shows the reason. An item that failed waits for you. But a run that starts for another item also tries the failed item again.

## How the app keeps plan.md right
`plan.md` on the main branch of GitHub says what shipit builds. A wrong box there makes shipit build an item again, or wait for no reason.
- **Reads:** the app fetches main once a minute, and reads only that `plan.md`. Edits in your main folder that are not on main do not count.
- **Merge button:** after the merge of an item, the app looks at main. The box of the item is not checked -> it checks it with a small PR.
- **Done:** one change at a time, from the newest main, in its own folder. The PR changes only that box. At the end the app reads main again, and says "checked" only when main shows it.
- **Chats:** the chat of an item never edits `plan.md`. A work chat edits it only when you ask for a change of the plan. These are rules in their texts, not locks.
- **A problem** shows in the lead chat.

## Claude and Codex
The app starts the `claude` and `codex` programs of your Mac, with the login that they have. It never reads or keeps a login. Signed out -> press **Sign in**: the program opens your browser. The app removes API keys from the environment of its chats, so a chat uses your plan and not a key.

The lead agent is Claude. For a new item chat you choose Claude or Codex next to "Talk with".

## What can happen without your yes
- **Merge of code:** never. No chat merges. Only your button merges, and only the code that you saw: new code on the branch stops the merge. A hook blocks a merge by a Claude chat (`hooks/agent_guard.py`). It reads the text of the command, so a script that merges is not found. shipit still merges small, proven PRs by itself when `auto-merge` is on ([shipit.md](shipit.md#automatic-merges)).
- **Merge of a finished task:** a PR that only checks your task in `plan.md` merges by itself. To turn that off in a repo: `touch .git/irs-owner-merges`.
- **Builds:** they start by themselves, and use your plan ([when](#when-a-build-starts-by-itself)). **Stop** turns that off for a repo.
- **Claude chats** run in auto mode: a check allows normal work and blocks risky actions. A question about a command shows in the chat.
- **Codex chats** can change files in their folder. For the network or another folder, Codex asks you in the chat.
- **The lead agent** changes no file. Its rules say that it starts, stops or changes something, or opens a work chat, only when you ask. That is a rule in its text, not a lock.
- **Cost:** each message uses your plan. When a run of shipit ends, the lead agent gets one message about it, but only after you used the lead chat one time. After **Clear context** it is quiet until you write again. A work chat uses your plan from its start.

## Where things are
| What | Where |
|---|---|
| Chats and their messages | `~/.claude/shipit/home/chats/`. **End chat** takes a chat off the list, and its messages stay there |
| The items that you checked off | `~/.claude/shipit/home/checked.json` |
| The last automatic start of each repo | `~/.claude/shipit/home/auto-start.json` |
| The repos that you added | `~/.claude/shipit/repos.txt` |
| Output of the runs that the app started | `~/.claude/shipit/home/runs/` |
| The facts of the last run that the app reads | `.git/shipit/wave-result.json` in each repo |
| Log of the app | `~/.claude/shipit/home/home.log` |
| The start at the login | `~/Library/LaunchAgents/com.irskills.shipit-home.plist` |
| Code | `home/`: `home.py` (start, and what each button does), `service.py` (the start at the login), `page.py` (Docker), `server.py`, `chats.py`, `claude_client.py`, `codex_client.py`, `accounts.py`, `repos.py`, `progress.py` (what the agents do now on one item), `actions.py`, `checked.py` (the items that you checked off), `plan_tick.py` (checks a finished task in `plan.md`), `auto_start.py` (when a build starts by itself), `work_folder.py` (the worktree of a work chat), `act.py` (the commands of the lead agent), `web/` |
| Rules of the agents | `rules/modes/home-lead.md`, `rules/modes/home-chat.md`, `rules/modes/home-work.md` |

Only your Mac can reach the app (`127.0.0.1`), and only a browser that `irs home` opened or that you allowed. The app keeps a hash of each login, not the login.

## Test a change of the app
The test container shows the page and the app of one branch, with made-up data, while the real app runs. You need Docker Desktop, a macOS computer and this repo.
```
python3 ~/.claude/plugins/marketplaces/irskills/tests/try_home.py start <branch>
python3 ~/.claude/plugins/marketplaces/irskills/tests/try_home.py stop
```
- `start` takes the code of the branch from GitHub, and prints a link. Open it. A folder works too, with its changes that are not committed: `start ~/Projects/Skills`. A new `start` replaces what was there.
- `stop` removes the container, its image and its data. The container also ends by itself after 60 minutes. An empty file `~/.claude/shipit/home-test.lock` and the build cache of Docker stay.
- There is one test container. It belongs to the folder where you type `start`. A `start` from another folder waits until it is free, and says who has it. `stop --force` ends the test of somebody else.
- It builds the image from the files of the branch, but has its own name (`shipit-dash-test`), ports (4757 and 4759) and folder. Its address is `localhost`, not `127.0.0.1`, so your browser does not send it the login of the real app.
- The start code (`home/page.py`) and `compose.yaml` always come from the folder of the `try_home.py` that you run. They run outside the sandbox. To test a change of them, run the `try_home.py` of that branch, after you read the change.
- The repo, the PR, the chats, `claude`, `codex`, `gh` and shipit are false. A sandbox of macOS runs the app: it cannot read your home folder, change other files or use the network. The sandbox cannot hide the environment of your other programs from it. So start only code that you trust with the tokens in there.
- After **Merge** or **Done**, the lead chat says that an item is not checked in plan.md, because the test has no GitHub.

An agent that changes the window does this in its own folder:
1. Run `python3 tests/try_home.py start main`, and take a picture of each screen that changes. This is "before".
2. Run `python3 tests/try_home.py start`, and take the same pictures, and one of each important state. This is "after". `skills/shipit/browser.py` opens a page and takes a picture. A state is missing -> add it to `tests/try_home_app.py` or `tests/home_world.py`.
3. Run `python3 tests/try_home.py stop`.
4. Look at each picture. It must show only made-up data.
5. Put them in the PR: write `![what it shows](./after.png)` in the text of the PR, and add `--attach after.png` to `gh pr create` or `gh pr edit`. Name each file one time only, or `gh` refuses all of them.
6. Write in the PR the `start` command with its branch, and what to click.

## Limits
- No planning sessions in the window yet: `irs grill`, `irs architecture` and `irs ready` still run in a terminal.
- A build that starts here also opens the terminal with the next planning session, as `shipit` does.
- A repo that ran shipit before version 2.13.0 shows its open PRs and your tasks. Questions and stopped builds show after its next run.
