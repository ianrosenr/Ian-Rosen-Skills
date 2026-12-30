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
- `irs home stop` stops the app, and it does not start at the login any more. A run of shipit goes on, and each chat continues at the next start. Each [terminal](#terminals) ends, with its programs.
- The app starts again by itself for a new version of the skills, but only when no chat and no run works, and no [terminal](#terminals) has a program besides its shell.
- Docker serves the page at `http://127.0.0.1:4747` (image `shipit-dash`, built again only when a file of the page changed, `home/container/`). The app on the Mac gives the data on port 4749, because a container cannot use your Claude login. The app opens Docker Desktop when it does not run. No Docker -> the app serves the page itself, on port 4749.
- You need Claude Code, `gh` (logged in) and Python 3.12 or later. Codex is optional.

## The window
| Part | What it does |
|---|---|
| List on the left | **[Terminal](#terminals)** at its top. Then how much of your plans is used, what waits for you, what works, what can start, your chats, your repos with **Chat**, **Build** and **Stop** |
| Lead agent in the middle | Always there. Ask it what happens. Tell it to start or stop shipit, to ask for a change in a PR, to open a work chat, or to tell something to an open chat. Press `/` to go to its text box |
| Item on the right | Opens when you click an item: its facts, its buttons and its own chat. `Esc` closes it |

To change the size of a panel, drag the border between two panels:
- The borders are between the list and the lead agent, between the lead agent and the item, below the facts of an item, and at the edges of each [pane](#terminals).
- With the keyboard, go to the border with `Tab`, then press the arrow keys.
- Double click a border to get the normal size again.
- The sizes stay after a reload. A window of 1080px or less has no borders and uses the normal sizes.

What an item shows:
| It waits because | Buttons |
|---|---|
| A PR needs your review | **Merge** (it asks one more time), **Read the code**, **Ask for a change**: your words go on the PR as a review, and the agents correct it. The PR is not from an item of a plan -> there is no **Ask for a change**: ask for the change in the chat |
| An agent has questions | **Answer the questions**: the planning agent asks them in the chat and writes the answers in the plan of the item |
| Only you can do the task | The steps, with their links and commands. The chat goes through them with you |
| A build stopped | The reason, and **Run shipit again** |

## Terminals
A terminal is your own shell in the window, for example to run a command that an agent gives you. Press **Terminal**, at the top of the list on the left. A small window also has it in its bar at the bottom. It opens a new login shell with the cursor in it, and it belongs to no chat. It is a real terminal (a pty): colors, `Ctrl+C`, arrow keys, `less` and `claude` work. Copy with `Cmd+C` and paste with `Cmd+V`.

The shell starts in the repo of the item or chat that is open on the right. None is open -> it starts in the folder with your repos.

"Terminal" is not **[Agent commands](#agent-commands)**: that pane only shows what an agent ran.

- **More than one:** press **Terminal** again. Change between them with the list in the title bar of the pane. **Hide** takes the pane off the screen, and **Show terminals** at the top of the list on the left brings it back.
- **Place:** "Terminal" and "Agent commands" are each a pane. With nothing open on the right, a pane is a column at the right edge, beside the lead agent. You open an item or a chat -> the pane moves to the bottom of the window, and its program goes on.
- **Move a pane:** drag its title bar to the right edge or to the bottom edge. A colored area shows the target, and `Esc` stops the drag. The arrow button in the title bar does the same. After that, the pane stays where you put it.
- **Size:** drag the border at the inner edge of a pane, or the border between two panes in one place. The program gets the new size. A new shell starts with the size of its pane. Place and size stay after a reload.
- **Small window:** 1080px or less has no drag and no borders. The pane is at the bottom.
- **Reload or close the window:** the programs go on. The pane shows each terminal again with its recent output. It draws each part of that output at the size that the pty had then, and then fits the pane. The pane does the same with output that came while it was hidden or its browser tab was in the background.
- **What ends a terminal:** **Close terminal**, then **Yes, end its programs**. Also `irs home stop`, a restart of your Mac, and a stop or a crash of the app. The end is for the shell and each program that it started, also a background job and a program that ignores SIGHUP (the signal of a closed terminal). A program that leaves the session by itself, as a server that makes itself a daemon does, can go on.
- **The shell ends** (`exit`): the terminal stays in the list with its output until you close it.
- **A new version of the skills:** the app starts again only when each terminal has only its shell. It then closes those idle terminals. A program in the background counts, and so does a `claude` that waits for you. A shell that keeps a helper program for its prompt is never idle. The app cannot find out -> the terminal counts as busy. A command that the shell runs itself, with no program (for example `read`), does not count.
- **Environment:** the app makes it new: `TERM`, `LANG` (UTF-8), `HOME`, `USER`, `SHELL` and a short `PATH`. Your shell files add the rest, as in the Terminal app. No key and no `IRS_` value of the app is in it.
- **Privacy:** what you type and what shows goes to no file, log, agent or chat. The app keeps the newest 1 MB of output of each terminal in memory, and the terminal modes that older output set (bracketed paste, arrow keys, full screen). Your shell keeps its own history file.
- **Who can use it:** only a browser with your login that also has its terminal key. No key of an agent opens a terminal. A browser gets the key at its first **Terminal**: your Mac asks if you pressed **Terminal** now, and says that this browser can then run any command. The page and the dialog show the same code of 4 digits. Press **Allow** only when they match, and the terminal opens. After a **No**, the app shows no new dialog for 10 seconds. The browser keeps the key. It asks again only when the app does not know the key, or cannot prove itself at a click on **Terminal** (for example after its file of the logins is new).
- Two windows show the same terminals. The size is the one of the window that set it last.

### Why it works like this
These parts are new in the app, or different from shipit:
| Part | Reason |
|---|---|
| Panes that you move (`web/panes.js`) | The owner wants a terminal beside the chat, not between its messages and its message box. The move is one part of its own, so chats and the list can use it later |
| A pty for each terminal (`pty_session.py`) | shipit reads the output of its programs through a pipe. A shell and `claude` need a real terminal |
| A process that owns each shell (`pty_guard.py`) | The runs of shipit go on when the app stops. A terminal must end, also after a crash. This process sees that the app is gone and ends the programs |
| One stream for the output of all terminals, apart from `/events` | A browser allows only 6 connections to the app. A flood of output in `/events` would cut off the window |
| Input, size, open and close are POSTs, no WebSocket | The HTTP server of the app and nginx already do them, with the same checks |
| A terminal needs a second key, not only the login cookie | A browser sends a cookie to each server on `127.0.0.1`, whatever its port. Another server there must not get a shell. The page keeps the key in the storage of its own address and sends it in a header |
| The dialog shows a code of the page | The owner sees that the dialog belongs to the page where they pressed **Terminal** |
| The app proves itself before the page sends the key (`/api/peer`) | While the app is down, another program can listen on its port. It cannot make the proof, so the page sends it no key. After a wrong proof, a click on **Terminal** removes the stored key and asks for a new one |
| The app keeps the terminal modes of dropped output (`pty_modes.py`) | A program sets bracketed paste or the full screen one time. A reload after much output still needs them |
| The page reads the stream with `fetch`, not with `EventSource` | `EventSource` cannot send a header |
| Old output is marked | The page can answer a question of a program to the terminal. For output that shows a second time, no answer goes to the shell |
| xterm.js in `home/web/` (`xterm-files.md` has the versions and hashes) | It draws the terminal. The page loads nothing from another server |
| `style-src-elem 'self' 'unsafe-inline'` in the Content-Security-Policy | xterm.js writes style elements. Scripts still come only from the app |

## Agent commands
Press **Agent commands** at the top of a chat to see each shell command of its agent, with its output. It opens a pane with the same place rules as a [terminal](#terminals), and both can be open. The pane shows one chat at a time: the button of another chat changes it. Press the button again, or **Close**, to close the pane. It works in each chat, with Claude and with Codex.
- You only watch: there is no input line. Ask in the chat for a command. The agent runs it, and the same checks as before apply.
- Each command shows its state: works, succeeded, failed (with its exit code), refused (with the reason, when there is one) or stopped. The output shows when the command ends.
- A command shows each control character as its code, for example `\r` or `\x1b`. The pane removes color codes only from an output.
- A command can succeed with exit code 1, for example `grep` with no match. The pane then shows the code.
- The pane shows the newest 100 commands. Of an output or a command with more than 20,000 characters, it shows the first 5,000 and the last 15,000, and says how many are cut.
- Text that looks like a password or a key shows as `(hidden)`. This can miss one, for example a password alone on a line. It can also hide normal text, for example the value after `token =`.
- **Clear context**, **End chat** and **Done** delete the commands that the app kept. The start of a command can still be in the old messages. Claude Code and Codex also keep their own records, with the output (`~/.claude/projects/`, `~/.codex/sessions/`). The app does not change those.
- Not in the pane: commands from before this version, and commands of a helper that a Claude agent starts.

## How much of your plans is used
The top left corner shows each limit of each provider that you are signed in to: how much is used in percent, and when the limit starts again. Each limit is a small runner game. The bird runs to the cactus, and the cactus is 100 %.
- Orange: 80 % or more. Red, on its back: the limit is full. A bird that stands: the number is old.
- The app starts the installed program to get the numbers: `/usage` of Claude Code, and `account/rateLimits/read` of Codex. This starts no model and uses nothing of your plan. The names are the ones of the programs.
- It reads them every 5 minutes, and one time more when a limit starts again. The servers limit how often a program can ask, so after a failure it waits 10 minutes, then 20, 40 and 60. No window is open -> it reads nothing.
- "Old numbers, from ..." -> the last read failed, or none came for 11 minutes. "Not known" -> there is no number, or its limit started again after the last read.
- Your plan does not have a limit -> it does not show. Costs, credits and spend limits do not show.
- An older Claude Code that gives no structured answer shows "Not known". Update it.

## An item that agents work on
Click an item of a run of shipit under "Working" to see what the agents do on it now. The pane only shows facts: it has no button that changes the build, and no chat. A PR that a chat works on opens its card and that chat.
- It shows the step now, when the step started, what the item must do, the link of the PR, and the newest actions of the agents. It reads them again every 3 seconds.
- "Your comments on PR ..." opens too. There you see the start of the run, because shipit does not write the start of each step.
- The item now waits for you -> its card opens in the same place. It ended in another way -> the pane shows the new state.
- The actions come from the files that Claude Code keeps for each session (`~/.claude/projects/`). shipit itself writes no live text.
- You see the names of programs and files, and the sentences that an agent writes. You do not see full commands, search words or output, because they can hold a secret. The app also hides text that looks like a key, but it cannot know each form of a secret.

## Work chats
Ask the lead agent for work that is not in a plan, for example "correct the text of the login page in app". It opens a work chat, which starts at once.
- The chat shows in the list on the left. It does not open by itself: click it to open it on the right. It is under "Working" while its agent or its build works, under "Waiting on you" when the agent asks you something, and else under "Chats". This is so for each separate chat. While it works on its open PR, the chat and the PR are one row under "Working". Write in it at any time. **Stop** stops what it does now, also its build. **End chat** does the same, closes the chat and takes it off the list.
- It has its own folder and branch: `<repo>-worktrees/work-<title>-<number>`, made from the newest main of GitHub. It is a git worktree, a second folder of the same repo. Your main folder and your uncommitted changes stay as they are.
- Its agent talks with you and writes the instructions. It changes no code. Other agents build and review the work, and then the PR opens (see the next part). It shows under "Waiting on you", with **Merge**.
- The folder stays after **End chat**, so no work is lost. To remove it after the merge, run this in the main folder: `git worktree remove ../<repo>-worktrees/<name>`.

### How the work is built and reviewed
The app starts the script `skills/shipit/work.py`, which uses the steps, the agents and the limits of shipit. Each agent is a new session. It gets the instructions, and not the conversation of the chat.
1. The agent of the chat writes the instructions: goal, why, results, your decisions, limits and files to read first.
2. An implementer builds the change, with tests, and commits it.
3. A reviewer compares the change with the instructions and the rules of the repo. At the same time, a security reviewer looks for security holes. Only documents, tests, lock files or generated files changed -> there is no security review.
4. Findings go to a new implementer. A review follows each correction. There are at most three reviews.
5. The last review is clean -> the script pushes the branch and opens the PR. The PR says which reviews ran, and shows the proof ([what it shows](#proof-in-the-pr-of-a-work-chat)). It never describes a security finding.
6. The script waits for the checks on GitHub, at most 20 minutes. Then the agent of the chat tells you the result.

A chat starts only its own build. Each chat has its own key, and `act.py build` and `continue` work only with the id of that chat. The lead agent asks a work chat with `act.py tell`.

- The chat shows each step, for example "Review 1: started".
- Not clean, or the security review did not run -> no push and no PR. The agent says what is wrong.
- An agent has a question that only you can decide -> the agent of the chat asks you.
- You want a change after the PR is open -> write it in the same chat. It gets the same review before the push, and goes on the same PR. The chat of the card of that PR is the same chat.
- A work chat can also correct another open PR, or its conflict with main. Give the number of the PR. For a conflict, the reviewers read the whole PR again. The app also corrects a new conflict by itself ([how](#when-a-pr-gets-a-conflict)). No reviewer reads that merge.
- A build goes on when the app stops or starts again. The build itself died -> the app starts it again at the step where it stopped, at most two times.
- After **Stop**, write "go on" to continue. An agent that was ready does not run again.
- Models: Sonnet writes the instructions, builds and corrects. Opus does the two reviews. `rules/contracts.json` says so.
- Cost: a small change in a very small repo used 0.10 to 0.30 USD of your plan for the build. A larger repo needs more. No new agent starts after 15 USD in one build (`LIMIT` in `work.py`).

## Proof in the PR of a work chat
A PR of a work chat has the same section `## Proof` as a PR of shipit. For each result that you asked for, it has one of these:
| It shows | What it means |
|---|---|
| A command and its real output, or a picture | The agent used the real feature. This is the strongest proof |
| "Only a test: ..." | Only a test shows it. The text says why no real use was possible |
| "Not proven: ..." | Nobody showed that it works. The text says why. Try it yourself before you merge |

- The reviewer makes the proof, and `work.py` writes it in the PR. The agent of the chat must run a script (`skills/shipit/pr_proof.py`) on the text of the PR before it says that the work is done. In most repos this is a rule in its text, not a lock.
- In the repo of these skills it is also a check on GitHub with the name `proof` (`.github/workflows/proof.yml`). It fails for each PR with no proof, from any tool, and says what is missing. It runs again when the text of the PR changes.
- A failed check stops the merge only when the rules of the repo require that check. Before that, GitHub shows it in red, and **Merge** still works.
- The check reads only the text. It cannot find a false proof, a result that nobody named, or a proof that is older than the newest commit. So read the proof yourself.

## Tell something to an open chat
You can write in a chat yourself, or ask the lead agent, for example "tell the login chat to also change the title". The lead agent sends it with `act.py tell`.
- The chat shows the message with "From the lead agent" above it. Its agent treats it as your message.
- An agent that works gets it at its next step, and its work goes on. An agent that rests starts.
- A chat that is compacted gets it after the compaction.
- A question with choices, or a yes for a command, stays open: only you answer it, in the window. The agent reads the message after your answer.
- A question in the text does not stay open: the message takes the chat off "Waiting on you". `act.py tell` says this to the lead agent.

## Images in a message
Copy an image, for example a screenshot (`Ctrl+Shift+Cmd+4`), and paste it in the text box of a chat with `Cmd+V`. A small preview shows above the text. The **×** on it removes it.
- A message can have more than one image, and it needs no text. Click a sent image to see it in full size.
- The types: PNG, JPEG, GIF (the agent sees only the first frame) and WebP.
- The limits: 7.5 MB for one image, 20 MB and 20 images for one message. The first two keep a message below the limits of Claude (10 MB for an image as base64 text, 32 MB for a request of Claude Code).
- An image that you did not send stays with its chat until you load the page again, like a text that you did not send.
- A copy from Excel or Word has a text and a picture of it. Only the text goes in the box.
- A Codex model that cannot see images -> the chat says so, and Codex does not get that message.
- The app keeps the images in its own folder, never in a repo. **End chat**, **Clear context** and **Done** delete them. Claude Code and Codex keep their own record of a conversation, and the app does not change it.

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

The list has three parts. Each part shows its count, and a part with nothing in it does not show:
| Part | What is in it |
|---|---|
| PRs | Each open PR, also a plan PR or a PR with a failed check. A PR with a question is under "Questions" |
| Questions | Each separate chat that asks you something, each item whose agent has questions for you, and each PR whose conflict needs your decision |
| Tasks | Your own tasks, and all else, for example a build that stopped or a plan that you must approve |

A chat asks you something when it shows a question with choices, wants a yes for a command, or ends its last message with a question.
- The app finds the last one in the text: the last paragraph has a sentence that ends with `?`. Code, tables and quoted text do not count. A bold question with text after it on the same line does not count. The rules of the agents say to put a question there. A question in another place does not show.
- Your answer takes the chat off the list, and **End chat** does too. A question in the text stays after a restart of the app. A question with choices, and a yes for a command, do not: write in the chat to go on.
- An item shows one time. Its chat asks something -> the item is under "Questions" and says "asks you", also when it has a PR. After your answer it goes back to its part.
- A second chat of the same item that asks has its own row. A second chat that works on the same PR also has its own row.
- An agent starts to work on a PR -> the PR moves to "Working" at once, and it does not count under "Waiting on you". The row says "an agent works on the PR". Click it to see the PR and the chat. The agent stops -> the PR goes back to "PRs".
- This is true for the chat of the item, and for the work chat that has the branch of the PR. An item that is not a PR does not move.
- A chat goes with one card only. First the app looks for the card where the chat started, then the PR of its branch, then a card of its item.
- A PR from a fork does not get the chat of its branch or its item.
- The agents that correct a PR after your comments also take it off "Waiting on you". Its row under "Working" is "Your comments on PR ...".
- Limit: a chat that works on a PR from another folder or branch is not known. Its PR does not move.
- The lead chat is always on the screen, so its questions are not on the list.

Each open PR of your repos is on the list, for any branch and also in a repo with no `plan.md`:
- An item and its PR have one card together.
- An item that agents of shipit work on now is under "Working", and its PR has no card in that time.
- A draft PR shows too. Its card says "Draft", and **Merge** is off.
- The PR of a work chat shows as soon as it is open. It is under "Working" while the chat works. New code after you opened the card stops the merge.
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
3. In that time the PR is under "Working". Its card goes away for that time. Then it comes back to "Waiting on you".

- **You must decide:** the two sides cannot both be true, for example two different limits. The branch stays as it is, and the card of the PR asks you one question. The card is under "Questions" and says "asks you". Your answer starts the agent again.
- **After a correction**, the card and a comment on the PR name the files that the agent changed. No reviewer read them, so shipit never merges this PR by itself. A docs-only PR is an exception: shipit merges each PR of only plan text.
- **One try:** the app tries one time for each pair of commits (the PR and main). It fails -> the card gives the reason, and **Try again**.
- **Somebody works on the branch:** the app waits. This is so for a chat or a run that works on it, for a chat of the PR with an open question, and for changes, commits or a rebase that is not complete on your Mac. A chat of the PR that works and the PR are one row under "Working". In the other cases the PR keeps its card, and for your files the card gives the reason. The app refuses your answer and **Try again** only while a chat or a run works on the branch, while such a chat waits for your answer, or while a correction runs in the repo. Send it again later. With changes, commits or a rebase, the app keeps your answer. An agent uses it when the branch is free.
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

The lead agent is Claude. For a new item chat you choose Claude or Codex next to "Talk with". Later you cannot change it: the two programs do not share a conversation.

### The model of a chat
A model is the AI that answers, for example Opus or Sonnet. The line above the text box always shows the program and the model of the chat, for example "Claude · Opus 5.6". Select another model in the same place. The conversation stays, and the change is only for this chat.

| The line says | What it means |
|---|---|
| in use | The program reported this model with its last answer |
| selected, starts with your next message | You selected it, or the program does not run now. No answer came from it yet |
| ... is in use, the new model starts ... | The agent works, and still uses the old model |
| ... is in use | The program uses another model than the selected one |

- **When a change starts:** with your next message. When Claude works, at its next step. When Codex works, after this turn. No work stops, and the list says it too.
- **The default** is the model of `rules/contracts.json`, and for Codex the one of your Codex settings. Select the line with "(default)" to go back to it.
- Your choice stays after a restart of the app, and after **Clear context**.
- **The list** comes from the installed programs, for your login. The app reads it each hour while a window is open, and this uses nothing of your plan. A Claude model with no auto mode is not on the list, because it would ask you about each command.
- Your account cannot use the model -> the chat says so. Select another one.
- The models of the builds and the reviews of shipit do not change.

## What can happen without your yes
- **A PR:** the build of a work chat pushes its branch and opens a PR, but only after a clean review. A hook and a false push address stop a push by the agent of the chat.
- **Merge of code:** never. No chat merges. Only your button merges, and only the code that you saw: new code on the branch stops the merge. A hook blocks a merge by a Claude chat (`hooks/agent_guard.py`). It reads the text of the command, so a script that merges is not found. shipit still merges small, proven PRs by itself when `auto-merge` is on ([shipit.md](shipit.md#automatic-merges)).
- **Merge of a finished task:** a PR that only checks your task in `plan.md` merges by itself. To turn that off in a repo: `touch .git/irs-owner-merges`.
- **Conflicts:** an agent corrects the conflict of your PR and pushes to its branch ([how](#when-a-pr-gets-a-conflict)). **Stop** turns that off for a repo.
- **Builds:** they start by themselves, and use your plan ([when](#when-a-build-starts-by-itself)). **Stop** turns that off for a repo.
- **Claude chats** run in auto mode: a check allows normal work and blocks risky actions. A question about a command shows in the chat.
- **Codex chats** can change files in their folder. For the network or another folder, Codex asks you in the chat.
- **The lead agent** changes no file. Its rules say that it starts, stops or changes something, opens a work chat, or writes in a chat, only when you ask. That is a rule in its text, not a lock.
- **Messages between chats:** only the lead agent can write in another chat. It has its own key for that, and the other chats do not get this key. A chat starts only its own build.
- **Terminals:** only you open one and type in it. No agent gets its input or its output. An agent that works on your Mac can still do what its own commands allow.
- **Cost:** each message uses your plan. When a run of shipit ends, the lead agent gets one message about it, but only after you used the lead chat one time. After **Clear context** it is quiet until you write again. A work chat uses your plan from its start.

## Where things are
| What | Where |
|---|---|
| Chats and their messages | `~/.claude/shipit/home/chats/`. **End chat** takes a chat off the list, and its messages stay there |
| The images that you sent | `~/.claude/shipit/home/chats/images/`, one folder for each chat |
| The commands of a chat, for **Agent commands** | `~/.claude/shipit/home/chats/<chat>.commands`. The app deletes the file with **Clear context**, **End chat** and **Done** |
| The items that you checked off | `~/.claude/shipit/home/checked.json` |
| The last automatic start of each repo | `~/.claude/shipit/home/auto-start.json` |
| How the last correction of a conflict ended | `.git/shipit/conflicts/<PR>.json` in each repo. Its output: `~/.claude/shipit/home/conflicts/` |
| The repos that you added | `~/.claude/shipit/repos.txt` |
| Output of the runs that the app started | `~/.claude/shipit/home/runs/` |
| The build of a work chat: its instructions, steps and results | `.git/shipit/work/<name of the folder of the chat>/` in the repo |
| The facts of the last run that the app reads | `.git/shipit/wave-result.json` in each repo |
| Log of the app | `~/.claude/shipit/home/home.log` |
| The start at the login | `~/Library/LaunchAgents/com.irskills.shipit-home.plist` |
| Code | `home/`: `home.py` (start, and what each button does), `service.py` (the start at the login), `page.py` (Docker), `server.py`, `chats.py`, `commands.py` (the commands for **Agent commands**), `terminals.py` (the terminals of the window), `pty_session.py` (one terminal), `pty_guard.py` (ends it), `pty_processes.py` (its processes), `pty_modes.py` (the modes of dropped output), `claude_client.py`, `codex_client.py`, `pictures.py` (the images in a message), `accounts.py`, `compact.py` (the summary for **Compact**), `usage.py` (how much of your plans is used), `models.py` (the models that a chat can use), `repos.py`, `question.py` (finds a question at the end of a message), `waiting.py` (where each item is, for the state of the lead agent), `progress.py` (what the agents do now on one item), `actions.py`, `checked.py` (the items that you checked off), `plan_tick.py` (checks a finished task in `plan.md`), `auto_start.py` (when a build starts by itself), `conflicts.py` (when a conflict is corrected; `skills/shipit/conflict_pr.py` does it), `work_folder.py` (the worktree of a work chat), `builds.py` (starts and shows the build of a work chat), `act.py` (the commands of the lead agent), `web/` |
| The build of a work chat | `skills/shipit/`: `work.py` (the steps), `work_md.py` (the instructions), `work_body.py` (the text of the PR) |
| Rules of the agents | `rules/modes/home-lead.md`, `rules/modes/home-chat.md`, `rules/modes/home-work.md` |

The output of a terminal is in no file.

Only your Mac can reach the app (`127.0.0.1`), and only a browser that `irs home` opened or that you allowed. The app keeps a hash of each login and of each terminal key, not the login or the key. In the same file it keeps the secret for its proofs, which opens nothing.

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
- The repo, the PR, the chats, `claude`, `codex`, `gh` and shipit are false. A sandbox of macOS runs the app: it cannot read your home folder, change other files or use the network. The sandbox is not a full wall: start only a branch that you trust.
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
- A build that starts here also opens the Terminal app of your Mac with the next planning session, as `shipit` does.
- A repo that ran shipit before version 2.13.0 shows its open PRs and your tasks. Questions and stopped builds show after its next run.
