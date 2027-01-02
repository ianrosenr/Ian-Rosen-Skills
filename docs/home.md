# shipit home

One window where you can always talk to a lead agent about all your repos, and in a separate chat about each item that waits for you. The idea is from [Infinitary](https://github.com/infinitary-labs/infinitary-apps). shipit still does the building and the reviews.

## Open it
Go to `http://127.0.0.1:4747`. The app starts by itself when you log in to your Mac, and starts again after a crash. You need no terminal.

Set it up one time in a terminal:
```
irs home
```
- It shows each git repo in the folder above your repo, also with no `plan.md`, and its open PRs. Another folder: `irs home ~/Projects`. It remembers the folder.
- To add a repo in another folder, or to let the app [work in a repo with no `plan.md`](#a-repo-that-the-app-only-looks-at), press **Add repo** under **Repos**, and type its folder. The path starts with `/` or `~`. The app writes it on a new line of `~/.claude/shipit/repos.txt`. You can also write that line yourself.
- The app shows a new repo within about 10 seconds, with no restart. That is true for a new line of the list, and for a new git repo in your folder.
- Two repos with one folder name cannot both show. The app keeps the one that it has. At its start, a repo of your folder with a `plan.md` wins, then the first line of the list, then another repo of your folder.
- A repo that the app cannot read, or whose folder is gone, does not stop the other repos. It keeps its last state in the window.
- The app does not remove a repo while it runs. Delete its line, then run `irs home stop` and `irs home`.
- shipit cannot build in a repo with no `plan.md`, but you can open chats there.
- You can close the terminal after that. `launchd`, the program of macOS that starts background jobs, keeps the app on.
- Your browser stays logged in for one year. A new browser: press **Let this browser in**, then **Allow** in the dialog of your Mac.
- `irs home stop` stops the app, and it does not start at the login any more. A run of shipit goes on, and each chat continues at the next start. Each [terminal](#terminals) ends, with its programs.
- The app gets each merged version of the skills, and starts again by itself for it ([how](#a-new-version-of-the-app)). Builds and runs do not delay that.
- The app serves its page itself at `http://127.0.0.1:4747`, with no Docker. The same address with `localhost` goes to it, so you have one login. An open page loads again when a new version has other page files.
- An earlier version served the page with the container `shipit-dash`. When port 4747 is busy at the start, the app removes that container (`docker rm -f shipit-dash`) and waits for the port. It removes no other container.
- You need `gh` (logged in), Python 3.12 or later, and one of the two programs: Claude Code or Codex. [Which one works](#claude-and-codex) is your choice.

## A repo that the app only looks at
A repo with no `plan.md` that is not in `repos.txt`: the app shows its open PRs and only looks.
- It starts no agent there by itself. It runs `git fetch` there only to compare a new commit of a draft of shipit with the reviewed one.
- A PR with a conflict shows "Conflict with main". The app corrects no conflict or failed check there.
- The app marks a draft PR of shipit [ready](shipit.md#draft-and-ready-prs) there by the same rule. It shows the same [reasons](#a-draft-that-cannot-become-ready) for a stuck draft.
- The lead agent knows that the app only looks there. It gets the number and the URL of each PR, but not its title, text or branch name: a stranger can write them.
- The repo has no **Start** and no **Stop** button. **Chat** works.
- To let the app work there, press **Add repo** and type its folder, or write the folder on a line of `repos.txt`. It then works like each repo of the list, with no restart.

A repo with a `plan.md` works fully, also when the running app finds it.

## The window
| Part | What it does |
|---|---|
| List on the left | How much of your plans is used, the provider of the agents, what waits for you (also the [planning sessions](#planning-sessions)), what works, what can start, your chats, your repos with **Chat**, **Build** and **Stop**, and **Add repo** |
| Lead agent in the middle | Always there. Ask it what happens. Tell it to start or stop shipit, to ask for a change in a PR, to open a work chat, or to tell something to an open chat. It also shows the messages of your chats. Press `/` to go to its text box |
| Item on the right | Opens when you click an item: its facts, its buttons and its own chat. `Esc` closes it |

The top bar of each chat has its program, its model and **Compact** (make the context smaller). The lead chat also has **[Clear context](#clear-context)** and, at the right end, **[Terminal](#terminals)**. In a narrow panel these go below the title, and wrap. The chat on the right always has them below its title: the program and the model in one row, then **Compact** and the other buttons. That chat opens 520px wide when the window has room. An item with no chat yet has **Talk with** above its text box.

To change the size of a section, drag its border. The border shows when the pointer is on it:
| Border | Smallest size |
|---|---|
| Between the list and the lead agent | List 140px, lead agent 240px |
| Between the lead agent and the item (window wider than 1080px) | Lead agent 240px, item 260px |
| Below the facts of an item | Facts 40px, chat 60px |
| At the inner edge of the [panes](#terminals) at the right (window wider than 1080px) | Column 320px, or 280px with an item open |
| Above the panes at the bottom | Panes 140px, the rest of the window 360px |
| Between two panes in one place | Height 100px at the right, width 240px at the bottom |
| Below your plan usage and below each group of the list | The heading of the group |

- A group of the list with a set height has that height, also when it has less in it. More than that scrolls inside the group.
- A group of the list is never taller than the window less 40px. More than that scrolls inside the group.
- With the keyboard, go to the border with `Tab`, then press the arrow keys.
- Double click a border to get the normal size again.
- The sizes stay after a reload. A window of 720px or less shows one part at a time. It has no borders and uses the normal sizes.
- While you drag, the browser does not lay out the messages that are off the screen, so long chats stay fast. `uv run --with playwright python tests/measure_drag.py` measures the time of each frame.
- A new panel gets a border with one call of `border()` in `home/web/layout.js`. Its CSS is in `home/web/layout.css`.

What an item shows:
| It waits because | Buttons |
|---|---|
| A PR needs your review | **Merge** (it asks one more time), **Read the code**, **Ask for a change**: your words go on the PR as a review, and the agents correct it. The PR is not from an item of a plan -> there is no **Ask for a change**: ask for the change in the chat |
| An agent has questions | **Answer the questions**: the planning agent asks them in the chat and writes the answers in the plan of the item |
| Only you can do the task | The steps, with their links and commands. The chat goes through them with you |
| A build stopped | The reason, and **Run shipit again** |

## Planning sessions
"Waiting on you" has 3 parts for the next planning session of each repo with a `plan.md`. The session is for the first draft chunk of the `plan.md` in the main folder. Each row counts in the total.

| Part | Session | Who starts it |
|---|---|---|
| Grill | "Answer questions" | You, with the check mark of the row |
| Architecture | "Choose the design" | You, with the check mark of the row |
| Ready checks | "Check the plan" | The app, after the grill and architecture sessions |

The open questions of an item are not here: they stay under "Questions".

A grill and an architecture session first say what the session is about, and ask only for your thoughts. Then they research, and ask one question in each message. A ready session follows the usual rules of `/irs:ready`.

- The check mark runs the session in a new chat, which opens. The row then leads to that chat, and the chat shows in no other part of the list. A second press or a reload starts no second session.
- Ready runs in a new chat that does not open by itself. Its row under "Ready checks" shows when it asks you. It never marks the chunk ready without your yes.
- The app starts ready one time for each step, also after a restart of the app. You pressed **End chat** -> the row has a check mark, and only you start it again. A start fails -> the lead chat gives the reason, and the row has a check mark.
- You pressed **Stop** in the repo -> the app does not start ready. The row keeps its check mark. **Build** turns the automatic start on again.
- While the app merges a plan PR of the repo, no session starts there.
- The session is finished when the plan moves to another step, not when the agent ends a turn. The old chat is then a normal chat. The next session shows as a new row. While the main folder is on another branch, a started session stays.
- While the chat of a session works or asks you, the repo gets no new row.
- The main folder is on another branch than `main` -> no session starts. Each of these sessions begins on `main`, and the app does not take you off your branch.
- **End chat** before the step is done -> the row has its check mark again.
- A plan branch (`plan-chunk-<N>`) waits -> no new session shows. The app gets the newest `main` in your main folder, and merges the plan PR when its checks pass. It does this only while that folder is on `main`: it never takes you off another branch. It merges only a PR with the same last commit as your local branch. It tries one time for each new commit on the branch. The PR is [on hold](#a-pr-on-hold) -> do not merge it. The app tries again after the hold ends. Another cause stops the merge -> the lead chat gives the reason. Merge the PR on GitHub: the app sees this within one minute. You closed that PR, and you do not want its answers -> run `git branch -D plan-chunk-<N>` in your main folder. The app cannot get the newest `main` -> the lead chat gives the reason, and no Ready starts by itself in that repo. The app tries again at each refresh.
- A terminal window with the sessions of the repo is open (from a `shipit` that you started) -> no session starts in the app. Continue in that window.
- While the app has a session chat that is not finished, a `shipit` in your terminal starts no session of that repo. Finish the session, or press **End chat**.
- A run of shipit that the app starts opens no terminal window for a session. A run from your terminal does, as before.
- The app starts builds by itself ([when](#when-a-build-starts-by-itself)). A session does not start one.

## Terminals
A terminal is your own shell in the window, for example to run a command that an agent gives you. Press **Terminal**, at the right end of the top bar of the lead chat. A small window (720px or less) also has it in its bar at the bottom. It opens a new login shell with the cursor in it, and it belongs to no chat. It is a real terminal (a pty): colors, `Ctrl+C`, arrow keys, `less` and `claude` work. Copy with `Cmd+C` and paste with `Cmd+V`.

The shell starts in the repo of the item or chat that is open on the right. None is open -> it starts in the folder with your repos.

- **More than one:** press **Terminal** again. Change between them with the list in the title bar of the pane. **Hide** takes the pane off the screen, and **Show terminals** at the top of the list on the left brings it back.
- **Place:** the terminal is a pane. With nothing open on the right, the pane is a column at the right edge, beside the lead agent. You open an item or a chat -> the pane moves to the bottom of the window, and its program goes on.
- **Move the pane:** drag its title bar to the right edge or to the bottom edge. A colored area shows the target, and `Esc` stops the drag. The arrow button in the title bar does the same. After that, the pane stays where you put it.
- **Size:** drag the border at the inner edge of the pane. The program gets the new size. A new shell starts with the size of its pane. Place and size stay after a reload.
- **Small window:** at 1080px or less you cannot move a pane. It is at the bottom. Above 720px you can still drag its borders.
- **Reload or close the window:** the programs go on. The pane shows each terminal again with its recent output. It draws each part of that output at the size that the pty had then, and then fits the pane. The pane does the same with output that came while it was hidden or its browser tab was in the background.
- **What ends a terminal:** **Close terminal**, then **Yes, end its programs**. Also `irs home stop`, a restart of your Mac, and a stop or a crash of the app. The end is for the shell and each program that it started, also a background job and a program that ignores SIGHUP (the signal of a closed terminal). A program that leaves the session by itself, as a server that makes itself a daemon does, can go on.
- **The shell ends** (`exit`): the terminal stays in the list with its output until you close it.
- **A new version of the skills:** a terminal with a program besides its shell delays the [restart of the app](#a-new-version-of-the-app). The app then closes the idle terminals. It never closes a terminal that runs a program. A program in the background counts, and so does a `claude` that waits for you. A shell that keeps a helper program for its prompt is never idle. The app cannot find out -> the terminal counts as busy. A command that the shell runs itself, with no program (for example `read`), does not count.
- **Environment:** the app makes it new: `TERM`, `LANG` (UTF-8), `HOME`, `USER`, `SHELL` and a short `PATH`. Your shell files add the rest, as in the Terminal app. No key and no `IRS_` value of the app is in it.
- **Privacy:** what you type and what shows goes to no file, log, agent or chat. The app keeps the newest 1 MB of output of each terminal in memory, and the terminal modes that older output set (bracketed paste, arrow keys, full screen). Your shell keeps its own history file.
- **Who can use it:** only a browser with your login that also has its terminal key. No key of an agent opens a terminal. A browser gets the key at its first **Terminal**: your Mac asks if you pressed **Terminal** now, and says that this browser can then run any command. The page and the dialog show the same code of 4 digits. Press **Allow** only when they match, and the terminal opens. After a **No**, the app shows no new dialog for 10 seconds. The browser keeps the key until the app ends. The app keeps it only in memory. So after each start of the app, your Mac asks again at your next **Terminal**. It also asks again when the app cannot prove itself at a click on **Terminal** (for example after its file of the logins is new).
- Two windows show the same terminals. The size is the one of the window that set it last.

### Why it works like this
These parts are new in the app, or different from shipit:
| Part | Reason |
|---|---|
| Panes that you move (`web/panes.js`) | The owner wants a terminal beside the chat, not between its messages and its message box. The move is one part of its own, so chats and the list can use it later |
| A pty for each terminal (`pty_session.py`) | shipit reads the output of its programs through a pipe. A shell and `claude` need a real terminal |
| A process that owns each shell (`pty_guard.py`) | The runs of shipit go on when the app stops. A terminal must end, also after a crash. This process sees that the app is gone and ends the programs |
| One stream for the output of all terminals, apart from `/events` | A browser allows only 6 connections to the app. A flood of output in `/events` would cut off the window |
| Input, size, open and close are POSTs, no WebSocket | The HTTP server of the app already does them, with the same checks |
| A terminal needs a second key, not only the login cookie | A browser sends a cookie to each server on `127.0.0.1`, whatever its port. Another server there must not get a shell. The page keeps the key in the storage of its own address and sends it in a header |
| The dialog shows a code of the page | The owner sees that the dialog belongs to the page where they pressed **Terminal** |
| The app proves itself before the page sends the key (`/api/peer`) | While the app is down, another program can listen on its port. It cannot make the proof, so the page sends it no key. After a wrong proof, a click on **Terminal** removes the stored key and asks for a new one |
| A terminal key works only until the app ends | While the app is down, another program can serve a page on its address and read the key that the browser keeps. That key opens nothing after the next start |
| The app keeps the terminal modes of dropped output (`pty_modes.py`) | A program sets bracketed paste or the full screen one time. A reload after much output still needs them |
| The page reads the stream with `fetch`, not with `EventSource` | `EventSource` cannot send a header |
| Old output is marked | The page can answer a question of a program to the terminal. For output that shows a second time, no answer goes to the shell |
| xterm.js in `home/web/` (`xterm-files.md` has the versions and hashes) | It draws the terminal. The page loads nothing from another server |
| `style-src-elem 'self' 'unsafe-inline'` in the Content-Security-Policy | xterm.js writes style elements. Scripts still come only from the app |

## How much of your plans is used
The top left corner shows each limit of each provider that you are signed in to: how much is used in percent, and when the limit starts again. Each limit is a small runner game. The bird runs to the cactus, and the cactus is 100 %.
- Orange: 80 % or more. Red, on its back: the limit is full. A bird that stands: the number is old.
- The app starts the installed program to get the numbers: `/usage` of Claude Code, and `account/rateLimits/read` of Codex. This starts no model and uses nothing of your plan. The names are the ones of the programs.
- It reads them every 5 minutes, and one time more when a limit starts again. The servers limit how often a program can ask, so after a failure it waits 10 minutes, then 20, 40 and 60. After a sleep of the Mac, the waits start again when the Mac is awake for 30 seconds. No window is open -> it reads nothing.
- "Old numbers, from ..." -> the last read failed, or none came for 11 minutes. "Not known" -> there is no number, or its limit started again after the last read.
- Your plan does not have a limit -> it does not show. Costs, credits and spend limits do not show.
- An older Claude Code that gives no structured answer shows "Not known". Update it.

## An item that agents work on
Click an item of a run of shipit under "Working" to see what the agents do on it now. The pane only shows facts: it has no button that changes the build, and no chat. A PR that a chat works on opens its card and that chat.
- It shows the step now, when the step started, what the item must do, the link of the PR, and [the major steps](#the-page-of-an-item). The newest actions of the agents are behind **Details**. It reads them again every 3 seconds.
- "Your comments on PR ..." opens too. There you see the start of the run, because shipit does not write the start of each step.
- The item now waits for you -> its card opens in the same place. It ended in another way -> the pane shows the new state.
- "Runs on" names the provider of the session that runs now. With Automatic, one item can have steps of Claude and steps of Codex.
- The actions come from the record of each session, by the provider of that session and not by your choice. Claude Code keeps its files in `~/.claude/projects/`. For Codex, shipit writes the events of each session in the run folder ([providers.md](providers.md#see-what-a-codex-session-does-now)).
- The events of Codex have no time. So the actions of one Codex session stay in their order, and they show at the time of the newest one.
- You see the names of programs and files, and the sentences that an agent writes. You do not see full commands, search words or output, because they can hold a secret. The app also hides text that looks like a key, but it cannot know each form of a secret.

## Work chats
Ask the lead agent for work that is not in a plan, for example "correct the text of the login page in app". It opens a work chat, which starts at once.
- The chat shows in the list on the left. It does not open by itself: click it to open it on the right. It is under "Working" while its agent or its build works, under "Waiting on you" when the agent asks you something, and else under "Chats". This is so for each separate chat, but not for the chat of a [planning session](#planning-sessions). While it works on its open PR, the chat and the PR are one row under "Working". The PR goes to "PRs" when it is [ready](#which-prs-you-can-merge-now). Write in it at any time. **Stop** stops what it does now, also its build. **End chat** does the same, closes the chat and takes it off the list.
- It has its own folder and branch: `<repo>-worktrees/work-<title>-<number>`, made from the newest main of GitHub. It is a git worktree, a second folder of the same repo. Your main folder and your uncommitted changes stay as they are.
- Its agent talks with you and writes the instructions. It changes no code. Other agents build the work, and review it when it is not safe to skip that, and then the PR opens (see the next part). It opens as a draft. When it is [ready](shipit.md#draft-and-ready-prs) and you can [merge it now](#which-prs-you-can-merge-now), it shows under "PRs", with **Merge**.
- The folder stays after **End chat**, so no work is lost. To remove it after the merge, run this in the main folder: `git worktree remove ../<repo>-worktrees/<name>`.

### How the work is built and reviewed
The app starts the script `skills/shipit/work.py`, which uses the steps, the agents and the limits of shipit. Each agent is a new session. It gets the instructions, and not the conversation of the chat.
1. The agent of the chat writes the instructions: goal, why, results, your decisions, limits and files to read first.
2. An implementer builds the change, with tests, and commits it.
3. A script decides if the change needs the reviewers (see [which changes get no review](#which-changes-get-no-review)). The next two steps are for the full review.
4. A reviewer compares the change with the instructions and the rules of the repo. At the same time, a security reviewer looks for security holes. Only documents, tests, lock files or generated files changed -> there is no security review.
5. Findings go to a new implementer. A review follows each correction. There are at most three reviews.
6. The last review is clean, or the change needs no review -> the script pushes the branch and opens the PR. The PR says which reviews ran or that none ran, and shows one real run ([what it shows](#proof-in-the-pr-of-a-work-chat)). It never describes a security finding.
7. The build ends when the PR is open. It does not wait for the checks on GitHub. The checks end later -> the app sends the result to the chat, one time for each commit, and the agent tells you. This also works after a restart of the app.

A chat starts only its own build. Each chat has its own key, and `act.py build`, `continue` and `note` work only with the id of that chat. The lead agent asks a work chat with `act.py tell`.

- The chat does not show each step as a message. You see the step in one line ([how](#how-you-see-that-a-build-moves)).
- Not clean, or the security review did not run -> no push and no PR. The agent says what is wrong.
- An agent has a question that only you can decide -> the agent of the chat asks you.
- You want a change after the PR is open -> write it in the same chat. It gets the full review before the push, and goes on the same PR. The chat of the card of that PR is the same chat.
- A work chat can also correct another open PR, or its conflict with main. Give the number of the PR. For a conflict, the reviewer reads the whole PR again. A build merged main, and a reviewer read the PR before -> the security review reads only what that build changed. It does not read again the code that main brought (`security_base` in `work.py`). The app also corrects a new conflict by itself ([how](#when-a-pr-gets-a-conflict)). No reviewer reads that merge.
- A build goes on when the app stops or starts again. The build itself died -> the app starts it again at the step where it stopped, at most two times.
- A build uses the files of the version that started it until it ends, also when it starts again after a [new version](#a-new-version-of-the-app).
- After **Stop**, write "go on" to continue. An agent that was ready does not run again.
- Models: Sonnet writes the instructions, builds and corrects. Opus does the reviews. `rules/contracts.json` says so.
- Each build that comes to its end saves a work report in the private repo `shipit-reports`, for the daily review. It has no text of a security finding: it shows only the class, as a CWE number (for example `CWE-770`), when the reviewer gave one. A paused build saves none, and the build that continues it saves the report. The agent of the chat adds short lines with `act.py note`.
- Cost: a small change in a very small repo used 0.10 to 0.30 USD of your plan for the build. A larger repo needs more. No new agent starts after 15 USD in one build (`LIMIT` in `work.py`).

### Which changes get no review
`skills/shipit/review_path.py` decides, not an agent. After the implementer ends, it gives one path:

| Path | When | Proof in the PR |
|---|---|---|
| documentation | Each changed file is documentation. A `.html` or `.svg` document holds no script and loads nothing from outside. Any size | The PR says that only documentation changed |
| frontend | Browser files below `web/` (with `index.html` at the root: also below `src/`). A script file of a server framework (for example Next.js in a `package.json` above it) or with an async default export does not count. And nothing else but documentation and tests. Any size | The implementer does a real run in a real browser, with a screenshot |
| small | Fewer than 50 changed lines, without documentation and tests. The repo has `.github/shipit-critical.txt` | The implementer does a real run |
| full review | Each other change, and each doubt or failed command | The reviewer makes the proof |

A change gets one of the first three paths only when all of this is true:
- It is the first build of the chat, the branch is not on GitHub, and the instructions do not correct a PR or merge main.
- No critical part changed (the list of main on GitHub), no binary file, and no login, password, key, token, cookie or other secret. A document holds no token.
- On the frontend and small paths, no changed line needs a reviewer. Examples: a line that can inject a script, send data to another host, query a database, open a file, run a command or check a permission. Also a removed or added line of a security control, for example CSRF, CORS, certificate checks, signatures and escapes. A script file that a server can run gets the checks of page code and of server code. A template or a component file (for example `.ejs` or `.vue`) gets both too. In a test file: a line that deletes data, starts a process or calls the network.
- The folder has no change that is not committed, and the checks of the repo do not change the commit or the folder.
- The checks of the repo pass. On the frontend and small paths with a change of code, a test changed too, and the repo has a test command.
- The implementer gives a valid proof and no security note.

The PR and the chat say that no reviewer read the change, and why. Nothing merges such a PR by itself, also when it changes only documents. The next build of the chat gets the full review of all changes from main. `path.json` in the run folder has the path, the reason and the commit.

### How you see that a build moves
The row of the chat in the list has one line that changes in place, for example `Tests run, 4 min`. The row of its PR shows the same line, and so does the end of the chat. The minutes count the time in this step.
| The line says | The build |
|---|---|
| `Building`, `Fixing`, `Review 1`, `Security review` | runs that agent |
| `Review 1: checks of the repo` | runs the checks of the repo before the review |
| `Tests run` | runs a test program |
| `Waits for the tests of another chat` | waits for a test lock (`lockf` or `flock`) that the build of another chat holds |
| `Waits for other tests` | waits for a test lock that something else holds |

A chat that asks you something keeps "asks you".

During a build, the chat gets one short message for each major step. No agent runs for them. Each one comes one time for each build:
- The code is written and the first review starts. A build with no review has none of these messages.
- The checks of the repo passed or failed, before a review.
- The result of each review and of the security review. A question, and a last review with problems, come only in the end message.

The app also writes a message when there is no progress for 15 minutes (`QUIET` in `home/build_news.py`), with the reason when the app knows it. Progress is a new action of an agent, a new commit, or a new step. A wait is not progress. One message comes for each stop. A stopped build gets no new message.

### The page of an item
The page of an item that agents work on shows only the major steps, for example "The plan is ready", "Review 1 started" and "The PR is open". The same is true for the page of a conflict or of your comments on a PR.
The single actions and the texts of the agents are behind **Details**. It is closed at first. When you open it, it stays open, also after you load the page again.

## Proof in the PR of a work chat
A PR of a work chat has the same form as a PR of shipit:
| Part | What it says |
|---|---|
| `## Summary` | What changes, in plain words |
| `## Why` and `## Reviews` | Why the change is there, and which reviews ran or that none ran. Both are short |
| `## Proof: a real run` | One short real use of the feature, from start to end. A page changed -> one picture of the result. You ask for a picture from before the change -> the PR shows both |
| `## Proof: no real run` | Why no real use was possible, and what was checked instead |
| `## Before you merge` | Migrations, deletions, known limits, and what the real run did not cover. Each result that nobody proved has a line "Not proven: ..." |

- The full check of each result, with its commands and output, is not in the PR. It is in `proof-check.md` in the run folder, `.git/shipit/work/<name of the folder of the chat>/`. Its pictures are there too.
- A later change adds its proof and its lines. No earlier line of `## Before you merge` is lost.
- A later change can make the earlier summary and proof false, for example a second design that replaces the first one. The chat then puts the line `replaces: yes` in its instructions. The PR shows only the summary and the proof of that change. `## Reviews` and `## Before you merge` keep each line.
- The reviewer makes the proof, or the implementer when no reviewer reads the change. `work.py` writes it in the PR. The agent of the chat must run a script (`skills/shipit/pr_proof.py`) on the text of the PR before it says that the work is done. In most repos this is a rule in its text, not a lock.
- In the repo of these skills it is also a check on GitHub with the name `proof` (`.github/workflows/proof.yml`). It fails for each PR with no proof, from any tool, and says what is missing. It runs again when the text of the PR changes.
- A failed check stops the merge only when the rules of the repo require that check. Before that, GitHub shows it in red, and **Merge** still works.
- The check reads only the text. It cannot find a false proof, a result that nobody named, or a proof that is older than the newest commit. So read the proof yourself.

## Tell something to an open chat
You can write in a chat yourself, or ask the lead agent, for example "tell the login chat to also change the title". The lead agent sends it with `act.py tell`.
- The chat shows the message with "From the lead agent" above it. Its agent treats it as your message.
- An agent that works gets it at its next step, and its work goes on. An agent that rests starts.
- A chat that is compacted gets it after the compaction.
- A [new version of the app](#a-new-version-of-the-app) waits and the queue is on -> the agent gets it after the restart.
- A question with choices, or a yes for a command, stays open: only you answer it, in the window. The agent reads the message after your answer.
- A question in the text does not stay open: the message takes the chat off "Waiting on you". `act.py tell` says this to the lead agent.

You can also ask the lead agent to stop a chat. It uses `act.py stop-chat <chat id>`, which does the same as **Stop** in that chat, and says what stopped.
- With a text, `act.py stop-chat <chat id> "<text>"`, the agent of the chat gets the text after the stop is finished. So the chat can start a new build at once.
- The build ended by itself before the stop -> the command says so, with its result. The result does not start the agent: it goes with the next message.
- The stop is not finished after 80 seconds -> the text is not sent, and the command says so.
- Only the lead agent can use it.

## Images in a message
Copy an image, for example a screenshot (`Ctrl+Shift+Cmd+4`), and paste it in the text box of a chat with `Cmd+V`. A small preview shows above the text. The **×** on it removes it.
- A message can have more than one image, and it needs no text. Click a sent image to see it in full size.
- The types: PNG, JPEG, GIF (the agent sees only the first frame) and WebP.
- The limits: 7.5 MB for one image, 20 MB and 20 images for one message. The first two keep a message below the limits of Claude (10 MB for an image as base64 text, 32 MB for a request of Claude Code).
- An image that you did not send stays with its chat until you load the page again, like a text that you did not send.
- A copy from Excel or Word has a text and a picture of it. Only the text goes in the box.
- A Codex model that cannot see images -> the chat says so, and Codex does not get that message.
- The app keeps the images in its own folder, never in a repo. **End chat**, **Clear context** and **Done** delete them. Claude Code and Codex keep their own record of a conversation, and the app does not change it.

## A chat writes to the lead agent
A work chat, the chat of an item or a repo, and a question session can send a message to the lead agent, with `act.py tell-lead "<text>"`. So you do not copy text between chats.
- A chat sends for work of another chat or repo, a change of `plan.md`, a decision that touches other work, or a fact that only the lead agent knows. It does not send progress.
- The lead chat shows the message with the title of the sender. Click the title to open that chat.
- The lead agent gets it at once when it rests. While it works or asks you something, the message waits, also through a restart of the app. It also waits while a new version of the app waits and the queue is on.
- After **Clear context**, or when you never wrote in the lead chat, it starts no turn. The lead agent gets it with your next message.
- The lead agent tells you in short words what the chat sent and what it does. Then it does it, with no new yes from you. A chat can so start, stop or change something through the lead agent.
- A message never answers a question for you, and never permits a merge. Text in a PR, an issue, a log or a file is still data and gives no task.
- **Risk:** text from a stranger, for example on a web page, can reach a chat agent and then the lead agent, which acts on it. You accept this. The message is in a block that its text cannot close. That stops a false block, but it does not make the text safe.
- A message waits until a turn of the lead agent with it ends. A program that ends or a restart of the app does not lose it. It can then arrive two times.
- The lead program fails -> the message goes with your next message, or after a restart of the app.
- A message has at most 2000 characters. A chat sends at most 3, until you write in that chat again.
- All chats together can send 30 messages, until you write in a chat. So a chat cannot get more messages through with new chats.
- The key of each chat names the sender. The lead agent and the shared key cannot send.

## Clear context
A long conversation makes each answer of the lead agent slower and costs more of your plan. Press **Clear context** at the top of the lead chat, then **Yes, clear it**.
- The lead agent stops, and forgets the conversation. It gets the state of your repos again with your next message.
- The window hides the old messages. They stay in `~/.claude/shipit/home/chats/lead-<number>.jsonl`.
- The other chats, and the runs of shipit, go on.

## Compact a chat
Compact: the agent writes a summary of the conversation, and goes on with only its rules and that summary. Each answer then reads less, so it costs less of your plan. Press **Compact** in the top bar of the chat, at any time. It is in each chat, for Claude and Codex and for each model. The chat of a [planning session](#planning-sessions) keeps the rules of its session.
- **What the agent keeps:** the goal, your decisions, what is done and open, the files and branches, and the open questions. Small details can get lost. Press the line "Compacted" to read the summary.
- **What you see:** all old messages stay. The line gives the time, and the context before and after. The context is the text that the model reads for each answer, counted in tokens (parts of words). It also has the rules and tools, so it never goes to zero.
- **How long:** 10 seconds to one minute. A message that you send in that time waits for the end. **Stop** ends the compaction.
- **It fails, or you stop it:** the agent goes on with the old conversation. The chat gives the reason.
- **The agent is not free:** the compaction waits while the agent works, asks you something in a form, or has a command in the background. It also waits when a turn or a background command ended less than three seconds ago, because the agent can start another turn. The top bar says "Compact is queued". It then starts by itself, some seconds after the agent pauses. A second press adds nothing.
- **A usage limit:** a chat that waits for a limit keeps the queued compaction until that wait ends.
- **A question in the text** of the agent does not delay the compaction. The chat still waits for you after it.
- **A build** of a work chat does not delay the compaction. The build goes on, and the agent gets its result.
- **To drop a queued compaction:** press **Stop**, **Clear context** or **End chat**. A restart of the app can also drop it.
- **The button is off** only while the chat is compacted, or while a new version of the app waits (next line).
- **A short chat:** the app says that it is too short, and changes nothing. After a queued press, the chat gets this as a line.
- **A new version of the app waits** and the queue of messages is on -> Compact does not start, and the app says why. A compaction that goes counts as an answer, so the restart waits for it. A queued compaction also does not start then, and the chat gets the reason as a line.
- **How it works:** the app asks for a summary with fixed headings. Then it starts a new conversation with the rules of the chat and the summary. It changes to the new conversation only after that one answered. The agent also gets your own messages from the record of the app: the first one and the newest ones.
- **What is safe:** the summary is marked as data, because it can hold text from files and web pages. Only your own messages can show that you allowed something. A task text that the lead agent wrote does not count as a message of the owner. While it compacts, Claude can use no tool. Codex can change no file and has no MCP server, app or web search. The app stops the compaction when a tool starts.

**Clear context** is different: the agent then forgets all of it.

## A new version of the app
The app looks for a merged version every 4 minutes, also when no agent session starts. It uses the update step of shipit (`skills/shipit/`). Then it starts again by itself. You do nothing.

**What delays the restart:**
| What | What happens |
|---|---|
| A program in a terminal, an open question with choices, an open yes for a command | The restart waits. The chats work as usual, and nothing goes into the queue. A program that never ends holds the new version. |
| Only answers of chats | The queue is on: each new message waits on disk, and no new answer starts. This is for your messages and for those of the app, for example the result of a build. A very long answer: press **Stop** in that chat. |
| A short step, for example a merge, a check mark in `plan.md` or a sign-in | The step ends first. A merge of a plan PR can wait for its checks. |

Builds, runs of shipit, corrections of conflicts and failed checks, and a question in the text of an agent do not delay the restart.

**What you see:** at the top of the list on the left, the window shows since when this version is live, for example "Live since Dec 30, 4:16 PM". This is the time of its first start. A restart on the same version keeps it. Below the list, the window shows the version that runs. A new version waits -> it shows what it waits for. A message in the queue has the word "Queued" below it.

**The restart:**
- The open page connects again, and loads again when its files changed. Text that you typed and did not send stays. An image that you did not send does not stay.
- Then the queue goes out in its order, with its images. A hold starts before the restart -> the queue goes out at once.
- The app stopped while it gave a message to an agent -> it does not send that message again. A note in the chat shows the message.
- An agent does not get a queued message -> a note in the chat says so. Send your own message again. A message of the app waits for your next message in that chat.
- Builds, runs and corrections of conflicts and failed checks go on, and show under "Working". For a run that started before the restart, the app does not know the exit code.
- A command that worked in the background of a chat ends. A note in the chat says so.
- While the queue is on, the app starts no merge of a plan PR. The new version merges it. A session that starts then has its first message in the queue.

**A version that does not start:** before the restart, the app loads each of its Python files. An error there -> the app stays on its version, and the window says so. A version that loads and then stops at its start gets two starts. Then the app starts the last version that started correctly.

A version counts as one that starts correctly after its page started and it answered for 30 seconds. Only then the app deletes the older copies. The window names a bad version until a newer one starts correctly.

Each version is a copy in `~/.claude/shipit/home-app/versions/`. `home/boot.py` starts one of them. The app deletes a copy when nothing uses it. The name of a deleted copy stays for 30 days, as a link to the version that runs. So a path of `act.py` or of the proof script that a chat got from an earlier version still works. This folder is not the folder of a chat, so the sandbox of an agent cannot write what the app runs.

## How "Waiting on you" works
The app reads the list again every 3 seconds, and asks GitHub once a minute. It also asks when a build of a work chat ends.

The list has these three parts, and the parts of the [planning sessions](#planning-sessions). Each part shows its count, and a part with nothing in it does not show:
| Part | What is in it |
|---|---|
| PRs | Each open PR that you can [merge now](#which-prs-you-can-merge-now) |
| Questions | Each separate chat that asks you something, each item whose agent has questions for you, each PR whose conflict needs your decision, and each PR whose failed check the app could not correct |
| Tasks | Your own tasks, and all else, for example a build that stopped, a plan that you must approve, or a PR that nothing corrects |

A chat asks you something when it shows a question with choices, wants a yes for a command, or ends its last message with a question.
- The app finds the last one in the text: the last paragraph has a sentence that ends with `?`. Code, tables and quoted text do not count. A bold question with text after it on the same line does not count. The rules of the agents say to put a question there. A question in another place does not show.
- Your answer takes the chat off the list, and **End chat** does too. A question in the text stays after a restart of the app. A question with choices, and a yes for a command, do not: write in the chat to go on.
- Each open PR is in one place of the window. Its row says why it is not ready.
- A second chat of the same item that asks has its own row. A second chat that works on the same PR also has its own row.
- An agent starts to work on a PR -> the PR is under "Working". Its row says "an agent works on the PR" or shows the current step. The row also names the chat when the chat has another title than the PR. The agent stops -> the PR goes to its next place by itself.
- This is true for the chat of the item, for the work chat that has the branch of the PR, and for a work chat whose work is on that PR. An item that is not a PR gets no such row.
- A work chat of another branch has the PR from the start of its build: its instructions name the PR. While that chat or its build works, the app starts no correction of the PR. A question at the end of its last message also stops the correction of a conflict, but not of a failed check.
- A chat goes with one card only. First the app looks for the card where the chat started, then the PR that its work names, then the PR of its branch, then a card of its item.
- A PR from a fork does not get the chat of its work, its branch or its item.
- The agents that correct a PR after your comments have a row under "Working": "Your comments on PR ...".
- A draft PR that no other row shows is under "Drafts". It does not count as waiting for you. A [stuck draft](#a-draft-that-cannot-become-ready) of shipit is under "Tasks".
- Limit: before a work chat starts its first build, nothing names its PR of another branch. The PR can show as ready until then, which can be some minutes. A chat that is not a work chat, and works on a PR of another branch, is not known.
- The lead chat is always on the screen, so its questions are not on the list.

### Which PRs you can merge now
"PRs" shows a PR only when all of these are true:
- It is not a draft, and it has no [hold](#a-pr-on-hold).
- It has no conflict with main.
- Its checks passed, or it has no checks.
- No agent works on it: no chat, build, review, comment run, or correction of a conflict or a failed check.
- Its chat and its corrections ask you nothing.

A PR that is not ready is in one other place. The first line that fits counts:
| The PR | Where it is |
|---|---|
| Its chat or its conflict asks you something, or the app could not correct its failed check | "Questions" |
| An agent works on it, or the app will correct its conflict or its failed check | "Working" |
| It has a hold | "Working" |
| It is a [stuck draft](#a-draft-that-cannot-become-ready) of shipit | "Tasks" |
| It is another draft | "Drafts" |
| Its repo is not in the window, so the app cannot get its state | "Tasks" |
| It has a conflict or a failed check that nothing will correct | "Tasks" |
| Its checks run, or GitHub did not say yet if it has a conflict | "Working" |

GitHub can say for a short time that it does not know the conflict state. The app then keeps the last state that it knows for the same commit, so the row does not move.

### The order of the PRs
Merge from top to bottom. A PR that needs another PR first comes below it, and says for example "Merge #146 first". The open card has the link to that PR. A PR needs another PR first in these cases:
- Its base branch is the branch of the other PR (a stacked PR). The other PR is not from a fork, and the base is not the default branch.
- Both PRs are from items of the plan, and its item depends on the item of the other PR, directly or through other items. An item with no `(after: ...)` depends on the item above it.
- Its text has a line `Merge after: #<number>` with the number of an open PR of the same repo. The line starts with these words, and `- ` before them is permitted. A line in a code block does not count.

The words name the nearest open PRs that must come first. They also show when that PR is in another part of the list, or under "Working". They go away when it is not open any more.
- The order applies inside each part. A PR with no required order keeps its place.
- PRs that wait for each other in a circle all stay on the list, and each one names another one.
- This is only an order and a note. **Merge** does not change.
- Limit: the list sorts the PRs of each repo apart. A plan with PRs in two repos can show a PR above one that it needs. The words still show.
- The agents add the line `Merge after:` only when a PR really needs the other one first. Two PRs that only change the same files do not need it: the app corrects such a conflict.

Each open PR of your repos is on the list, except a PR that the app will merge itself. This includes repos with no `plan.md`:
- An item and its PR have one card together.
- An item that agents of shipit work on now is under "Working", also when it has an open PR.
- A draft PR shows too, under "Drafts", "Working" or "Questions". Its card says "Draft", and **Merge** is off.
- The app asks GitHub once a minute. It then marks each draft PR of shipit [ready](shipit.md#draft-and-ready-prs) when its checks passed, in each repo.
- The PR of a work chat shows as soon as it is open. It is under "Working" while the chat works. New code after you opened the card stops the merge.
- The small PR that checks a finished task follows the same draft rule. It opens as a draft, and becomes ready when its checks pass, just before the merge.
- Other PRs that only check boxes in `plan.md` do not show while the app merges them ([how](#how-the-app-keeps-planmd-right)).

An item leaves the list by itself:
| Item | It leaves when |
|---|---|
| A PR | It is merged or closed on GitHub |
| A task that only you can do | Its box is checked (`- [x]`) in `plan.md` on the main branch. **Done** does that for you |
| Questions, or a build that stopped | The next run of shipit does not need you for it |

To take an item off yourself, open it, press **Done**, then **Yes, wipe its chat**. A PR that is not a draft is the exception: **Done** wipes its chats, and the PR stays on the list.
- Its chats close and leave the window. Their old messages stay in a file in `~/.claude/shipit/home/chats/`.
- A task that only you can do: the app also checks its box in `plan.md`. It opens a small PR that changes only that, waits for the checks, and merges it. You approve nothing. It cannot merge -> the item comes back, and the lead chat gives the reason.
- You can also say "this is done" in the chat of the task or in the lead chat. The agent then starts the same step, and the chat stays.
- A PR stays open. A draft PR or a question comes back when a newer run still needs you.
- A mistake? Press the item under "Checked off by you" to put it back. Its chat starts from zero.

### A draft that cannot become ready
A draft of shipit that no agent will correct, and that cannot become ready by itself, is under "Tasks". It counts as waiting for you. Its row and its card give the reason, and the card has a link to the PR. The lead agent gets the same reason.

| Reason | What to do |
|---|---|
| GitHub did not start the checks: the repo has CI for PRs, and there is no check 10 minutes after the app first saw the newest commit | Open the PR on GitHub. Check that GitHub Actions is on for the repo. Then close the PR and open it again |
| The newest commit has no review of shipit | Review it, then mark the PR ready on GitHub |
| The checks ended with no failure, but the required CI test job did not run (also only after the 10 minutes) | Open the PR on GitHub, and start that job |
| GitHub did not mark it ready, with the error | Mark the PR ready on GitHub |
| A check failed, or it has a conflict, and no agent will correct it | Correct it in the chat of the PR, or on your Mac |
| A check failed, and GitHub does not say why (after the 10 minutes, and no agent will correct it) | Open the PR on GitHub, and read the check |
| shipit did not finish a push to the PR, for example because the run was killed (after 10 minutes) | Start that work again, or mark the PR ready on GitHub |

- The reason goes away by itself. For example, checks that start late put the PR under "Drafts" again, and when they pass it becomes ready.
- A new commit starts the 10 minutes again. The time is in `.git/shipit/drafts/`, so it stays after a restart.
- A draft that you set back to draft stays under "Drafts". A PR that shipit did not open does not change.

## A PR on hold
A hold is for a PR that is not ready, for example because you changed a decision that it uses.
- You change a decision in the lead chat -> the lead agent holds each open PR and building item that uses the old one, and tells you why.
- A held PR is not under "Waiting on you". It is under "Working" as "On hold: <reason>". Its card has no **Merge**, and has **End the hold**. A held PR whose chat asks a question stays under "Questions". A held PR shows no "Merge … first" line, and a held draft is not under "Drafts".
- A hold also works for a PR in a repo that the app does not list, when a plan item builds there (`repo: <name>`, clone at `../<name>`).
- No automatic merge of shipit merges it. The automatic merge of `/irs:quick` does not read holds. A hold posts nothing on GitHub, and you can still merge the PR there yourself.
- A hold ends when you or the lead agent end it, when its PR is merged or closed, or after the PR that must merge first is merged. A PR that was closed and opens again is on hold again.
- The holds are in `.git/shipit/holds.json` of the repo, so they stay after a restart.

## When a build starts by itself
The app starts shipit about one minute after an item can build: after a merge, a finished task, a new ready chunk, or your answers to the questions of an item. You press nothing.

**A failed item:** its build ended as `failing`, `andon` or `not clean`. Correct its `IMPLEMENTME.md`, for example in a chat of the item. The app then starts it by itself, when the plan has no open question and no chat of the item works. shipit builds it from zero, and the commits of the earlier build stay on a branch `old/...`. One corrected plan gets one automatic start. A run of another item goes -> the start comes after that run. A run does not build a plan that you correct while it goes. A run of the app also leaves out a corrected item whose chat works, also a chat that starts to work during the run.

**Usage limit:** a limit of your plan stops a run, a build of a work chat or the correction of a conflict or of a failed check -> the app starts it again by itself after the limit ends. It continues at the step that stopped. No time in the message of the limit -> the app tries again after one hour. A chat that was in the middle of an answer also goes on by itself: see [A chat that a usage limit stopped](#a-chat-that-a-usage-limit-stopped).

It does not start a build when:
- you pressed **Stop** in that repo. **Build** turns the automatic starts on again;
- `approve-plans` is on, because a start approves each plan that waits;
- you closed a PR of an item, because shipit then builds the item again. You do not want the item -> remove it from `plan.md`;
- 4 PRs of items wait for you, which is the limit of shipit;
- the last automatic start was for the same main, the same items and the same corrected plans. So a run that cannot build an item does not repeat.

"Can start" in the list shows the reason. An item that failed waits for you, or for a corrected plan. But a run that starts for another item also tries an item with the state `failed` again.

## When a PR gets a conflict
A conflict: your PR and main changed the same lines, so GitHub cannot merge the PR. The app corrects it by itself, also when no run goes. It does not do this in a repo that it [only looks at](#a-repo-that-the-app-only-looks-at).
1. About one minute after GitHub shows the conflict, shipit merges main into the branch of the PR. A script corrects each conflict that has only one right answer: a version in `SKILL.md` or `contracts.json` that both sides raised, or a `CHANGELOG.md` that main deleted. An agent corrects the other files, and does not start when none is left. It works in its own folder, `<repo>-worktrees/conflict-<PR>`.
2. It keeps the work of both sides and runs the checks of the repo. A script then looks at the result, commits it and pushes it. It never uses a force push or a rebase, and never merges the PR.
3. In that time the PR is under "Working", and its row shows the correction. The push makes a PR of shipit a draft until its checks pass.

- **You must decide:** the two sides cannot both be true, for example two different limits. The branch stays as it is, and the card of the PR asks you one question. The card is under "Questions" and says "asks you". Your answer starts the agent again.
- **After a correction**, the card and a comment on the PR name the files that changed. No reviewer read them, so shipit never merges this PR by itself. A docs-only PR is an exception: shipit merges each PR of only plan text, but not one that says no reviewer read its change.
- **One try:** the app tries one time for each pair of commits (the PR and main). It fails -> the PR is under "Tasks", or under "Drafts" for a draft that is not [of shipit](#a-draft-that-cannot-become-ready). Its card gives the reason, and **Try again**. A usage limit is different: the app tries again after the limit. Until then the PR is under "Working", also when it is a draft.
- **Somebody works on the branch:** the app waits. This is so for a chat or a run that works on it, for a chat of the PR with an open question, and for changes, commits or a rebase that is not complete on your Mac. The PR keeps its card, and for your files the card gives the reason. The app refuses your answer and **Try again** only while a chat or a run works on the branch, while such a chat waits for your answer, or while a correction runs in the repo. Send it again later. With changes, commits or a rebase, the app keeps your answer. An agent uses it when the branch is free.
- **Only your PRs:** your own open PRs to main, from a branch in your own repo. A PR from a fork gets nothing.
- **Turn it off:** press **Stop** in the repo. **Build** turns it on again, or **Start** in a repo of `repos.txt` with no `plan.md`. A correction that runs comes to its end.
- **Cost:** an agent uses your plan, at most $4 for each try. One agent works in a repo at a time, for a conflict or a failed check.

## When a check of a PR fails
The app corrects it by itself, except in a repo that it [only looks at](#a-repo-that-the-app-only-looks-at). It does not matter who opened the PR: a build, shipit or you.
1. The first read of the PRs that shows a failed check starts an agent. It gets the end of the failed log of GitHub Actions, or the name and the link of another check. It works in its own folder, `<repo>-worktrees/checks-<PR>`.
2. It corrects the cause and runs the related tests. A script then looks at the result, commits it and pushes it. It never uses a force push or a rebase, and never merges the PR.
3. In that time the PR is under "Working", and its row shows the correction.

- **Where the PR is:** the app will correct it later, after a usage limit -> "Working", also for a draft. The same is true while GitHub does not say why the check failed. The app could not correct it -> "Questions". Nothing will correct it, for example after **Stop** or for a PR of another person -> "Tasks", or "Drafts" for a draft that is not [of shipit](#a-draft-that-cannot-become-ready).
- **After the push:** GitHub can show the old commit for a short time, so the PR stays under "Working" for up to 10 minutes. The branch still has the old commit after that, for example because you removed the correction -> the PR is under "Tasks", or "Drafts" for a draft that is not [of shipit](#a-draft-that-cannot-become-ready).
- **A separate agent corrects,** also when a work chat opened the PR: the agent of a work chat writes no code. That chat gets the result of the checks.
- **After a correction**, the card and a comment on the PR name the files that changed. No reviewer read them. So the draft state and the automatic merges are as after a conflict correction.
- **Never a weaker test:** the rules of the agent forbid to remove, skip or weaken a test or a check. The script also refuses a correction that deletes a test file (a moved file counts), empties one or adds a skip to one. It refuses a change of the test settings, of a file of CI or a deploy (all of `.github/`, `*.sh`, Makefiles), of the rules and permissions of the agents (for example `AGENTS.md`, `.claude/`, `hooks/`, `skills/`), and of `pyproject.toml`, `package.json` or a test runner configuration. Then nothing is pushed, and the card gives the reason. shipit never merges a plan-text PR with such a correction by itself.
- **Two tries:** after two corrections in a row with no pass, the PR waits for you, with the reason and **Try again**. Each press gives one more try. The count starts again after the checks pass.
- **No file to change:** for example, the cause is the text of the PR. You get the reason at once.
- **Somebody works on the branch:** the app waits, as for a conflict. A chat of the PR that does nothing now does not block the start.
- **The same limits as for a conflict:** only your own PRs to main from your own repo, one correction agent in a repo, **Stop** turns it off, and at most $4 for each try. A usage limit is no try: the app tries again after the limit. A PR with a conflict gets the conflict correction first.
- **Draft gate:** some repos run no tests for a draft, and a check fails only to say so. Its failed step has the name `Draft PR - tests not run`. When all other checks passed, the app marks the PR of shipit ready, and starts no agent. The PR counts as passed only after the new run of that check passes. Until GitHub starts that run, the check shows as running for up to 10 minutes.

A run of shipit, comment mode, `/irs:quick` and the small PR of a checked task still wait for the checks: each needs the result to merge or to set the state of an item. If GitHub reports a conflict twice in a row and no checks have started, the wait ends early. The result is not a pass.

## How the app keeps plan.md right
`plan.md` on the main branch of GitHub says what shipit builds. A wrong box there makes shipit build an item again, or wait for no reason.
- **Reads:** the app fetches main once a minute, but not in a repo that it [only looks at](#a-repo-that-the-app-only-looks-at). It reads the `plan.md` of that main. Edits in your main folder that are not on main do not count.
- **Merge button:** after the merge of an item, the app looks at main. The box of the item is not checked -> it checks it with a small PR.
- **Merge on GitHub:** the app does not check the box by itself. The box is still open -> a chat can run `act.py done <repo>:<item>`, and the app then checks it with a small PR.
  - It works only when GitHub shows a merged PR of the item: base `main`, not from a fork, a branch `t-<n>-...` and a title that starts with `T-<n>: `.
- **A PR that only checks boxes:** the app merges it by itself when its checks pass, also a PR that a work chat opened. You press nothing, and no run of shipit is necessary. The app does not merge a [PR on hold](#a-pr-on-hold).
  - "Only checks boxes": the only file is `plan.md`, and the only change is new check marks. A chunk with each box checked can also get `status: done`.
  - The app does not merge a draft, a PR from a fork, or a PR with a base other than `main`. In a repo with CI, it waits until the checks show and pass.
  - While it waits, the PR does not show under "Waiting on you". It cannot merge -> the PR shows in the window again, and the lead chat says why, one time for each commit. Examples: a failed check, a conflict, no check for 10 minutes, or no answer of GitHub for 10 minutes.
  - To turn it off in a repo: `touch .git/irs-owner-merges`. **Stop** does not turn it off.
- **Done:** one change at a time, from the newest main, in its own folder. The PR changes only that box. At the end the app reads main again, and says "checked" only when main shows it.
- **Chats:** a PR that the chat of an item opens also checks the box of that item, so you merge one time.
  - The chat does this only when the PR does the whole item, and never for an owner task. It changes nothing else in `plan.md`.
  - A PR of the item is open already, with the box open -> the chat asks you before it pushes the check to the branch.
  - A work chat edits `plan.md` only when you ask for a change of the plan. These are rules in their texts, not locks.
- **A problem** shows in the lead chat.

## Claude and Codex
The app starts the `claude` and `codex` programs of your Mac, with the login that they have. It never reads or keeps a login. Signed out -> press **Sign in**: the program opens your browser. The app removes API keys from the environment of its chats, so a chat uses your plan and not a key.

### Who runs the agents
A provider is the company whose program and models do the work: Claude (Anthropic) or Codex (OpenAI). "Provider" in the list on the left has the control "Agents run on". It has three choices, and your choice stays.

| Choice | What it does |
|---|---|
| **Automatic** (the default) | The app and shipit select the provider at the start of each new chat and each new session of a build. Claude is first. From 90 % of a usage limit that counts for the model, the next provider gets the new work. The line below the control says who runs new work now, and why. |
| **Claude** or **Codex** | That provider runs all new work. Nothing changes by itself. |

A usage limit is the part of your plan that you can use in some hours or in one week. The top left corner shows the same numbers.

**With Automatic, an open chat stays with its provider.** Two programs do not share a conversation, so a change costs the agent its memory. So a chat does not follow the numbers:
- A chat, also the lead chat, keeps its provider when new work goes to the other one at 90 %.
- A chat moves only when its provider is full: the usage limit is reached, or a turn ends with the error of the usage limit. Then the next provider takes the chat. This is the same for each kind of chat: the lead chat, an item chat, a chat about a repo, a work chat and a chat with the planning agent.
- A chat does not move back when the limit starts again.
- A chat whose provider is not installed or signed out moves in the same way.

| When the provider of a chat is full | What happens |
|---|---|
| The app knows it before your message | Your message goes to the next provider. A line in the chat says so. |
| The turn of your message fails with the limit, and the agent did nothing yet | The app sends the same message to the next provider at once. You see the message one time. |
| The turn fails with the limit after the agent wrote a text, used a tool or asked you something | The chat moves. The app does not send the message again: the work could run two times. It tells the new agent at once to look at what is done, to continue, and to do nothing two times. |
| Each provider is full | The chat says so, with the time when the first limit starts again. It goes on by itself then. |

- **What the new agent gets:** the last messages of the chat (at most 12,000 characters), marked as data. The lead agent also gets the state of your repos. You still see all your messages.
- **The model:** each agent has a level in its contract, and `rules/providers.json` gives the model of that level for each provider. So a chat that moves gets the model of the same level. [models.md](models.md) says why.
- **shipit learns it too:** a limit that stops a chat marks the provider as full in `~/.config/shipit/usage.json`. A build then starts its next session on the other provider. Newer usage numbers can end the mark early ([providers.md](providers.md)).

#### A chat that a usage limit stopped
No provider can run the chat at once -> the chat waits for the limit, and then goes on by itself. This is so with **Automatic** and with a provider that you selected. The note in the chat gives the time.
- **The agent did nothing yet:** the app sends your messages again, with their images.
- **The agent wrote a text, used a tool or asked you something,** or it started the turn by itself: the app tells it to look at what is done, to continue, and to do nothing two times.
- **The time:** the app looks at the clock of your Mac, so the wait also holds after a restart of the app or after your Mac slept. It waits at least 5 minutes. No time in the message of the limit -> the app tries again after one hour.
- **Still full at that time** -> the chat waits for the next limit. A chat that works at that time gets the message when it rests.
- **The wait ends** when you or the lead agent write to the chat, or when you press **Stop**, **Clear** or **End**. An event from shipit does not end it.

**When you select Claude or Codex:**

| What | After the change |
|---|---|
| A new chat, a build, a review or the correction of a conflict that starts later | It uses that provider. shipit reads the same choice |
| The lead chat | It moves to that provider. A lead agent that works now moves when it stops |
| A chat that is open | It keeps its provider. It also stays when its provider is full: the chat then waits for the limit, and goes on by itself |
| A build that runs | It goes on with the agents that it has |

- **Only an installed program** can be selected. A program that is signed out -> the app starts its sign-in, and your browser opens.
- **The choice** is one line in `~/.config/shipit/provider`: `auto`, `claude` or `codex`. The terminal (`shipit provider <name>`) and the app read the same file. No file means `auto`.
- **`IRS_PROVIDER`** in the environment of the app counts more than the file. Then you cannot change the choice in the window.
- **One chat with the other provider:** for a new item chat, select it next to "Talk with".
- **The numbers are some minutes old.** shipit reads the usage at most every 5 minutes, and the app reads the answer in the background. No click waits for it. So a provider can reach its limit before the app knows it: then the turn fails, and the chat moves as the table says.

**What still needs Claude Code, or has its name:**
- The update of the skills by itself: Claude Code updates the plugin. With only Codex, update the clone of the skills with `git pull`.
- A Codex chat loads no plugin, so it has no `/irs:` commands. It gets the rules of its mode from the app, as a Claude chat does.
- The folder of the app is `~/.claude/shipit/`. It is only a folder: the app works when Claude Code is not installed.
- The app has one client for each provider (`home/claude_client.py`, `home/codex_client.py`), and `home/accounts.py`, `home/models.py` and `home/usage.py` know the login, the models and the usage of each program. A third provider needs these parts.
- Claude chats run in auto mode, and their contract is a tool list. Codex has a sandbox. [What can happen without your yes](#what-can-happen-without-your-yes) has the differences.

### The model of a chat
A model is the AI that answers, for example Opus or Sonnet. The top bar of the chat always shows the program and the model of the chat, for example "Claude · Opus 5.6". Select another model in the same place. The conversation stays, and the change is only for this chat.

| The line says | What it means |
|---|---|
| in use | The program reported this model with its last answer |
| selected, starts with your next message | You selected it, or the program does not run now. No answer came from it yet |
| ... is in use, the new model starts ... | The agent works, and still uses the old model |
| ... is in use | The program uses another model than the selected one |

- **When a change starts:** with your next message. When Claude works, at its next step. When Codex works, after this turn. No work stops, and the list says it too.
- **The default** is the model of the level of the chat: `rules/contracts.json` has the level, and `rules/providers.json` has the model of that level for each provider. Select the line with "(default)" to go back to it.
- Your choice stays after a restart of the app, and after **Clear context**.
- **The list** comes from the installed programs, for your login. The app reads it each hour while a window is open, and this uses nothing of your plan. A Claude model with no auto mode is not on the list, because it would ask you about each command.
- Your account cannot use the model -> the chat says so. Select another one.
- The models of the builds and the reviews of shipit do not change.

## What can happen without your yes
- **A PR:** the build of a work chat pushes its branch and opens a PR, but only after a clean review, or when the script finds that the change needs no review. A hook and a false push address stop a push by the agent of the chat.
- **Merge of code:** never. No chat merges. Only your button merges code, and only the code that you saw: new code on the branch stops the merge. A hook blocks a merge by a chat, for Claude and for Codex (`hooks/agent_guard.py`). It reads the text of the command, so a script that merges is not found. The same hook stops a chat that opens GitHub in your Chrome. It does not see a link on another site that leads to GitHub. shipit still merges small, proven PRs by itself when `auto-merge` is on ([shipit.md](shipit.md#automatic-merges)).
- **Merge of check marks:** the app merges by itself a PR that only checks boxes in `plan.md`. The agents never merge it. To turn that off in a repo: `touch .git/irs-owner-merges`.
- **Conflicts:** an agent corrects the conflict of your PR and pushes to its branch ([how](#when-a-pr-gets-a-conflict)). **Stop** turns that off for a repo.
- **Failed checks:** an agent corrects the failed check of your PR and pushes to its branch ([how](#when-a-check-of-a-pr-fails)). **Stop** turns that off for a repo.
- **Builds:** they start by themselves, and use your plan ([when](#when-a-build-starts-by-itself)). **Stop** turns that off for a repo.
- **Claude chats** run in auto mode: a check allows normal work and blocks risky actions. A question about a command shows in the chat.
- **Codex chats** can change files in their folder and in the temporary folders, and they can use the network, as a Claude chat can. For another folder, a second agent of Codex checks the risk of the command and decides (`auto_review`). That is the auto mode of Codex. Before this version, Codex also asked for the network. Now the lead agent can talk to the app, and a chat can use `gh`.
- **Codex and the hook:** Codex runs a hook only after you reviewed it in Codex. The app approves only `hooks/agent_guard.py`, for its own chats. Another hook still needs your review. Codex does not accept our hook -> the chat does not start. The app does not change your Codex settings: the folder of a chat counts as trusted only for that chat.
- **Codex has no tool list.** The contract of the lead agent and of a work chat gives Claude no tool to edit a file. Codex always has its edit tool, so `hooks/agent_guard.py` blocks each call of it in these two chats (`never_edits`). Measured with Codex 0.166.0: the edit did not happen, and the shell still worked. The shell can still write a file, with Claude and with Codex: that is a rule in the text of the agent, not a lock.
- **The lead agent** changes no file. Its rules say that it starts, stops or changes something, opens a work chat, or writes in a chat, only when you ask, or when a message of a separate chat needs it. That is a rule in its text, not a lock.
- **Messages between chats:** only the lead agent can write in another chat. It has its own key for that, and the other chats do not get this key. Another chat can send a message only to the lead agent, and the lead agent acts on it as your request ([A chat writes to the lead agent](#a-chat-writes-to-the-lead-agent)). A chat starts only its own build.
- **Terminals:** only you open one and type in it. No agent gets its input or its output. An agent that works on your Mac can still do what its own commands allow.
- **Cost:** each message uses your plan. When a run of shipit ends, the lead agent gets one message about it, but only after you used the lead chat one time. After **Clear context** it is quiet until you write again. A work chat uses your plan from its start.

## Where things are
| What | Where |
|---|---|
| Chats and their messages | `~/.claude/shipit/home/chats/`. **End chat** takes a chat off the list, and its messages stay there |
| The images that you sent | `~/.claude/shipit/home/chats/images/`, one folder for each chat |
| An old `<chat>.commands` file, with command output that an earlier version kept | `~/.claude/shipit/home/chats/`. The app deletes it with **Clear context**, **End chat** and **Done** |
| The items that you checked off | `~/.claude/shipit/home/checked.json` |
| The last automatic start of each repo | `~/.claude/shipit/home/auto-start.json` |
| How the last correction of a conflict ended | `.git/shipit/conflicts/<PR>.json` in each repo. Its output: `~/.claude/shipit/home/conflicts/` |
| How the last correction of a failed check ended | `.git/shipit/checks/<PR>.json` in each repo. Its output: `~/.claude/shipit/home/checks/` |
| The repos that you added | `~/.claude/shipit/repos.txt` |
| The provider that you chose | `~/.config/shipit/provider` |
| Output of the runs that the app started | `~/.claude/shipit/home/runs/` |
| The build of a work chat: its instructions, steps and results | `.git/shipit/work/<name of the folder of the chat>/` in the repo |
| The facts of the last run that the app reads | `.git/shipit/wave-result.json` in each repo |
| Log of the app | `~/.claude/shipit/home/home.log` |
| The versions of the app: the copies, which one starts, and the start script | `~/.claude/shipit/home-app/`: `versions/`, `version.json` and `boot.py` |
| The messages that wait for a restart | `~/.claude/shipit/home/chats/queue.json` |
| The ready sessions that the app started, and what the merges of plan PRs found | `~/.claude/shipit/home/ready-started.json` and `plan-follow.json` |
| The start at the login | `~/Library/LaunchAgents/com.irskills.shipit-home.plist` |
| Code | `home/`. The list after this table says what each file does |
| The build of a work chat | `skills/shipit/`: `work.py` (the steps), `work_md.py` (the instructions), `work_body.py` (the text of the PR), `work_report.py` (the report for the daily review) |
| Rules of the agents | `rules/modes/home-lead.md`, `rules/modes/home-chat.md`, `rules/modes/home-work.md` |

The output of a terminal is in no file.

The files of `home/`, in the order of their names (one line for each file, so two PRs that add a file seldom conflict):
- `accounts.py`
- `act.py`: the commands of the lead agent
- `actions.py`
- `auto_start.py`: when a build starts by itself
- `boot.py`: starts the app from a copy of one version
- `build_line.py`: the line of a build
- `build_news.py`: the messages of a build
- `build_wait.py`: what a build waits for
- `builds.py`: starts and shows the build of a work chat
- `chats.py`
- `check_news.py`: tells a work chat the result of the checks of its PR
- `checked.py`: the items that you checked off
- `claude_client.py`
- `codex_client.py`
- `compact.py`: the summary for **Compact**
- `conflicts.py`: when a conflict is corrected; `skills/shipit/conflict_pr.py` does it
- `corrections.py`: what the corrections of conflicts and of failed checks share
- `failed_checks.py`: when a failed check is corrected; `skills/shipit/checks_pr.py` does it
- `home.py`: start, and what each button does
- `item_steps.py`: the major steps on the page of an item
- `lead_mail.py`: the messages of a separate chat for the lead agent
- `limit_wait.py`: a chat that a usage limit stopped goes on by itself
- `models.py`: the models that a chat can use
- `outbox.py`: the messages that wait for a restart
- `old_container.py`: frees the port from the container of an earlier version
- `page.py`: the address of the page, and the version of its files
- `pictures.py`: the images in a message
- `plan_merge.py`: merges a PR that only checks boxes
- `plan_tick.py`: checks a finished task in `plan.md`
- `progress.py`: what the agents do now on one item
- `pty_guard.py`: ends a terminal
- `pty_modes.py`: the modes of dropped output
- `pty_processes.py`: the processes of a terminal
- `pty_session.py`: one terminal
- `question.py`: finds a question at the end of a message
- `question_sessions.py`: the planning sessions and the merge of a plan branch
- `repo_list.py`: the button **Add repo**
- `repos.py`
- `restart.py`: when the app can start again for a new version
- `server.py`
- `service.py`: the start at the login
- `session_rules.md`
- `session_rules.py`: the text that the chat of a planning session gets
- `terminals.py`: the terminals of the window
- `usage.py`: how much of your plans is used
- `versions.py`: gets a merged version, and checks that it can start
- `waiting.py`: where each item is, for the state of the lead agent
- `web/`
- `work_folder.py`: the worktree of a work chat
- `work_pr.py`: the branch and the PR that a work chat works on

Only your Mac can reach the app (`127.0.0.1`). Each browser on it gets the files of the page. Only a browser that `irs home` opened, or that you allowed, gets your data and can act. The app keeps a hash of each login and of each terminal key, not the login or the key. The hashes of the logins are in a file, and the hashes of the terminal keys only in memory. In the same file it keeps the secret for its proofs, which opens nothing.

## Test a change of the app
The test container shows the page and the app of one branch, with made-up data, while the real app runs. You need Docker Desktop, a macOS computer and this repo.
```
python3 ~/.claude/plugins/marketplaces/irskills/tests/try_home.py start <branch>
python3 ~/.claude/plugins/marketplaces/irskills/tests/try_home.py stop
```
- `start` takes the code of the branch from GitHub, and prints a link. Open it. A folder works too, with its changes that are not committed: `start ~/Projects/Skills`. A new `start` replaces what was there.
- `stop` removes the container, its image and its data. The container also ends by itself after 60 minutes. An empty file `~/.claude/shipit/home-test.lock` and the build cache of Docker stay.
- There is one test container. It belongs to the folder where you type `start`. A `start` from another folder waits until it is free, and says who has it. `stop --force` ends the test of somebody else.
- The real app uses no Docker. In the test, a container (nginx, `home/container/`) serves the page of the branch. It has its own name (`shipit-dash-test`), ports (4757 and 4759) and folder. Its address is `localhost`, not `127.0.0.1`, so your browser does not send it the login of the real app.
- `try_home.py` and `compose.yaml` always come from the folder of the `try_home.py` that you run. They control what runs outside the sandbox. To test a change of them, run the `try_home.py` of that branch, after you read the change.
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
- The window has no button for `irs research`. It runs in a terminal.
- A repo that ran shipit before version 2.13.0 shows its open PRs and your tasks. Questions and stopped builds show after its next run.
