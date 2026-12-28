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
| List on the left | How much of your plans is used, what waits for you, what works, what can start, your chats, your repos with **Build** and **Stop** |
| Lead agent in the middle | Always there. Ask it what happens. Tell it to start or stop shipit, to ask for a change in a PR, or to open a work chat. Press `/` to go to its text box |
| Item on the right | Opens when you click an item: its facts, its buttons and its own chat. `Esc` closes it |

What an item shows:
| It waits because | Buttons |
|---|---|
| A PR needs your review | **Merge** (it asks one more time), **Read the code**, **Ask for a change**: your words go on the PR as a review, and the agents correct it. The PR is not from an item of a plan -> there is no **Ask for a change**: ask for the change in the chat |
| An agent has questions | **Answer the questions**: the planning agent asks them in the chat and writes the answers in the plan of the item |
| Only you can do the task | The steps, with their links and commands. The chat goes through them with you |
| A build stopped | The reason, and **Run shipit again** |

## How much of your plans is used
The top left corner shows each limit of each provider that you are signed in to: how much is used in percent, and when the limit starts again. Each limit is a small runner game. The bird runs to the cactus, and the cactus is 100 %.
- Orange: 80 % or more. Red, on its back: the limit is full. A bird that stands: the number is old.
- The app starts the installed program to get the numbers: `/usage` of Claude Code, and `account/rateLimits/read` of Codex. This starts no model and uses nothing of your plan. The names are the ones of the programs.
- It reads them every 5 minutes, and one time more when a limit starts again. The servers limit how often a program can ask, so after a failure it waits 10 minutes, then 20, 40 and 60. No window is open -> it reads nothing.
- "Old numbers, from ..." -> the last read failed, or none came for 11 minutes. "Not known" -> there is no number, or its limit started again after the last read.
- Your plan does not have a limit -> it does not show. Costs, credits and spend limits do not show.
- An older Claude Code that gives no structured answer shows "Not known". Update it.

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
- It changes the code, runs the tests and opens a PR. No reviewer agent of shipit reads this PR, so read it yourself. It shows under "Waiting on you", with **Merge**.
- The folder stays after **End chat**, so no work is lost. To remove it after the merge, run this in the main folder: `git worktree remove ../<repo>-worktrees/<name>`.

## Clear context
A long conversation makes each answer of the lead agent slower and costs more of your plan. Press **Clear context** at the top of the lead chat, then **Yes, clear it**.
- The lead agent stops, and forgets the conversation. It gets the state of your repos again with your next message.
- The window hides the old messages. They stay in `~/.claude/shipit/home/chats/lead-<number>.jsonl`.
- The other chats, and the runs of shipit, go on.

## Compact a chat
Compact: the agent writes a summary of the conversation, and goes on with only its rules and that summary. Each answer then reads less, so it costs less of your plan. Press **Compact** above the text box. It is in each chat, for Claude and Codex and for each model.
- **What the agent keeps:** the goal, your decisions, what is done and open, the files and branches, and the open questions. Small details can get lost. Press the line "Compacted" to read the summary.
- **What you see:** all old messages stay. The line gives the time, and the context before and after. The context is the text that the model reads for each answer, counted in tokens (parts of words). It also has the rules and tools, so it never goes to zero.
- **How long:** 10 seconds to one minute. A message that you send in that time waits for the end. **Stop** ends the compaction.
- **It fails, or you stop it:** the agent goes on with the old conversation. The chat gives the reason.
- **The button is off** while the agent works or asks you something. A command that still works in the background also stops a compaction, because it would end.
- **A short chat:** the app says that it is too short, and changes nothing.
- **How it works:** the app asks for a summary with fixed headings. Then it starts a new conversation with the rules of the chat and the summary. It changes to the new conversation only after that one answered. The agent also gets your own messages from the record of the app: the first one and the newest ones.
- **What is safe:** the summary is marked as data, because it can hold text from files and web pages. Only your own messages can show that you allowed something. A task text that the lead agent wrote does not count as a message of the owner. While it compacts, Claude can use no tool. Codex can change no file and has no MCP server, app or web search. The app stops the compaction when a tool starts.

**Clear context** is different: the agent then forgets all of it.

## How "Waiting on you" works
The app reads the list again every 3 seconds, and asks GitHub once a minute.

Each open PR of your repos is on the list, for any branch and also in a repo with no `plan.md`:
- An item and its PR have one card together.
- An item that agents of shipit work on now is under "Working", and its PR has no card in that time.
- A draft PR shows too. Its card says "Draft", and **Merge** is off.
- The PR of a work chat shows as soon as it is open, also while the chat works. New code after you opened the card stops the merge.
- The small PR that checks a finished task does not show while the app merges it.

An item leaves the list by itself:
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

## When a PR gets a conflict
A conflict: your PR and main changed the same lines, so GitHub cannot merge the PR. The app corrects it by itself, in each repo of the window, also with no `plan.md` and when no run goes.
1. About one minute after GitHub shows the conflict, an agent merges main into the branch of the PR. It works in its own folder, `<repo>-worktrees/conflict-<PR>`.
2. It keeps the work of both sides and runs the checks of the repo. A script then looks at the result, commits it and pushes it. It never uses a force push or a rebase, and never merges the PR.
3. In that time the PR is under "Working". Then it comes back to "Waiting on you".

- **You must decide:** the two sides cannot both be true, for example two different limits. The branch stays as it is, and the card of the PR asks you one question. Your answer starts the agent again.
- **After a correction**, the card and a comment on the PR name the files that the agent changed. No reviewer read them, so shipit never merges this PR by itself. A docs-only PR is an exception: shipit merges each PR of only plan text.
- **One try:** the app tries one time for each pair of commits (the PR and main). It fails -> the card gives the reason, and **Try again**.
- **Somebody works on the branch:** the app waits. This is so for a chat or a run that works on it, and for changes or commits on your Mac that are not on GitHub. The card then names the folder.
- **Only your PRs:** your own open PRs to main, from a branch in your own repo. A PR from a fork gets nothing.
- **Turn it off:** press **Stop** in the repo. **Build** turns it on again, or **Start** in a repo with no `plan.md`. A correction that runs comes to its end.
- **Cost:** an agent uses your plan, at most $4 for each try. One agent works in a repo at a time.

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
- **Conflicts:** an agent corrects the conflict of your PR and pushes to its branch ([how](#when-a-pr-gets-a-conflict)). **Stop** turns that off for a repo.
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
| How the last correction of a conflict ended | `.git/shipit/conflicts/<PR>.json` in each repo. Its output: `~/.claude/shipit/home/conflicts/` |
| The repos that you added | `~/.claude/shipit/repos.txt` |
| Output of the runs that the app started | `~/.claude/shipit/home/runs/` |
| The facts of the last run that the app reads | `.git/shipit/wave-result.json` in each repo |
| Log of the app | `~/.claude/shipit/home/home.log` |
| The start at the login | `~/Library/LaunchAgents/com.irskills.shipit-home.plist` |
| Code | `home/`: `home.py` (start, and what each button does), `service.py` (the start at the login), `page.py` (Docker), `server.py`, `chats.py`, `claude_client.py`, `codex_client.py`, `accounts.py`, `compact.py` (the summary for **Compact**), `usage.py` (how much of your plans is used), `repos.py`, `progress.py` (what the agents do now on one item), `actions.py`, `checked.py` (the items that you checked off), `plan_tick.py` (checks a finished task in `plan.md`), `auto_start.py` (when a build starts by itself), `conflicts.py` (when a conflict is corrected; `skills/shipit/conflict_pr.py` does it), `work_folder.py` (the worktree of a work chat), `act.py` (the commands of the lead agent), `web/` |
| Rules of the agents | `rules/modes/home-lead.md`, `rules/modes/home-chat.md`, `rules/modes/home-work.md` |

Only your Mac can reach the app (`127.0.0.1`), and only a browser that `irs home` opened or that you allowed. The app keeps a hash of each login, not the login.

## Limits
- No planning sessions in the window yet: `irs grill`, `irs architecture` and `irs ready` still run in a terminal.
- A build that starts here also opens the terminal with the next planning session, as `shipit` does.
- A repo that ran shipit before version 2.13.0 shows its open PRs and your tasks. Questions and stopped builds show after its next run.
