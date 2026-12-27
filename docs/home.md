# shipit home

One window where you can always talk to a lead agent about all your repos, and in a separate chat about each item that waits for you. The idea is from [Infinitary](https://github.com/infinitary-labs/infinitary-apps). shipit still does the building and the reviews.

## Open it
Go to `http://127.0.0.1:4747`. The app starts by itself when you log in to your Mac, and starts again after a crash. You need no terminal.

Set it up one time in a terminal:
```
irs home
```
- It shows each repo with a `plan.md` in the folder above your repo. Another folder: `irs home ~/Projects`. It remembers the folder.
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
| Lead agent in the middle | Always there. Ask it what happens. Tell it to start or stop shipit, or to ask for a change in a PR. Press `/` to go to its text box |
| Item on the right | Opens when you click an item: its facts, its buttons and its own chat. `Esc` closes it |

What an item shows:
| It waits because | Buttons |
|---|---|
| A PR needs your review | **Merge** (it asks one more time), **Read the code**, **Ask for a change**: your words go on the PR as a review, and the agents correct it |
| An agent has questions | **Answer the questions**: the planning agent asks them in the chat and writes the answers in the plan of the item |
| Only you can do the task | The steps, with their links and commands. The chat goes through them with you |
| A build stopped | The reason, and **Run shipit again** |

## Claude and Codex
The app starts the `claude` and `codex` programs of your Mac, with the login that they have. It never reads or keeps a login. Signed out -> press **Sign in**: the program opens your browser. The app removes API keys from the environment of its chats, so a chat uses your plan and not a key.

The lead agent is Claude. For a new item chat you choose Claude or Codex next to "Talk with".

## What can happen without your yes
- **Merge:** never. Only your button merges, and only the code that you saw: new code on the branch stops the merge. A hook blocks a merge by a Claude chat (`hooks/agent_guard.py`). It reads the text of the command, so a script that merges is not found. shipit still merges small, proven PRs by itself when `auto-merge` is on ([shipit.md](shipit.md#automatic-merges)).
- **Claude chats** run in auto mode: a check allows normal work and blocks risky actions. A question about a command shows in the chat.
- **Codex chats** can change files in their folder. For the network or another folder, Codex asks you in the chat.
- **The lead agent** changes no file. Its rules say that it starts, stops or changes something only when you ask. That is a rule in its text, not a lock.
- **Cost:** each message uses your plan. When a run of shipit ends, the lead agent gets one message about it, but only after you used the lead chat one time.

## Where things are
| What | Where |
|---|---|
| Chats and their messages | `~/.claude/shipit/home/chats/`. **End chat** takes a chat off the list, and its messages stay there |
| Output of the runs that the app started | `~/.claude/shipit/home/runs/` |
| The facts of the last run that the app reads | `.git/shipit/wave-result.json` in each repo |
| Log of the app | `~/.claude/shipit/home/home.log` |
| The start at the login | `~/Library/LaunchAgents/com.irskills.shipit-home.plist` |
| Code | `home/`: `home.py` (start, and what each button does), `service.py` (the start at the login), `page.py` (Docker), `server.py`, `chats.py`, `claude_client.py`, `codex_client.py`, `accounts.py`, `repos.py`, `actions.py`, `act.py` (the commands of the lead agent), `web/` |
| Rules of the agents | `rules/modes/home-lead.md`, `rules/modes/home-chat.md` |

Only your Mac can reach the app (`127.0.0.1`), and only a browser that `irs home` opened or that you allowed. The app keeps a hash of each login, not the login.

## Limits
- No planning sessions in the window yet: `irs grill`, `irs architecture` and `irs ready` still run in a terminal.
- A build that you start here also opens the terminal with the next planning session, as `shipit` does.
- A repo that ran shipit before version 2.13.0 shows its open PRs and your tasks. Questions and stopped builds show after its next run.
