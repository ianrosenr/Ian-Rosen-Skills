"""The commands of the lead agent. The chat of an item uses `done` too, and each separate chat uses `tell-lead`. Each one asks the app, which does the work.

    act.py state                      what builds and what waits for the owner, in each repo
    act.py card <repo>:<item>         all facts of one item
    act.py start <repo>               start shipit in a repo
    act.py stop <repo>                no new agent starts, and the agents that run come to their end
    act.py change <PR url> <text>     put the words of the owner on the PR, and start the agents that correct it
    act.py new <repo> <title> <text>  open a chat that starts to work on the text at once, in its own worktree
    act.py build <chat id> <text>     only for a work chat: start the agents that build what the instructions say, and review it when needed
    act.py continue <chat id>         only for a work chat: go on with its build at the step where it stopped
    act.py note <chat id> <text>      only for a work chat: add lines to the report of its build, for the daily review
    act.py done <repo>:<item>         check a finished item in plan.md with a small PR, and merge that PR: an owner task that the owner did, or an item whose PR is merged
                                     The app also merges, with no command, an open PR that only checks boxes in plan.md, when its checks pass
    act.py chats                      the separate chats
    act.py chat <chat id>             the last messages of one chat
    act.py tell <chat id> <text>      send a text to a separate chat, also while its agent works. Only the lead agent can do this
    act.py tell-lead <text>           only for a separate chat: send a message to the lead agent
    act.py stop-chat <chat id> [text] the same as Stop in a separate chat: its build and its agent. Then the agent gets the text. Only the lead agent can do this
    act.py open <repo>:<item>         show the owner an item in the window
    act.py hold <PR url or repo:item> <reason> [PR url that must merge first]
                                      the PR, or the item that still builds, is not ready and no automatic merge of shipit merges it. Only the lead agent can do this
    act.py release <PR url or repo:item>  end the hold. Only the lead agent can do this
There is no other merge: only the owner merges code, with the button on the card.
"""

import json
import os
import sys
import urllib.error
import urllib.request

COMMANDS = {"state": 0, "card": 1, "start": 1, "stop": 1, "change": 2, "new": 3, "build": 2, "continue": 1, "note": 2, "done": 1, "chats": 0, "chat": 1, "tell": 2, "tell-lead": 1, "stop-chat": (1, 2), "open": 1, "hold": (2, 3), "release": 1}


def main():
    words = sys.argv[1:]
    counts = COMMANDS.get(words[0]) if words else None
    if len(words) - 1 not in (counts if isinstance(counts, tuple) else (counts,)):
        sys.exit(__doc__)
    request = urllib.request.Request(f"{os.environ['IRS_HOME_URL']}/agent", json.dumps({"do": words[0], "words": words[1:]}).encode(),
                                     {"Content-Type": "application/json", "Authorization": f"Bearer {os.environ['IRS_HOME_TOKEN']}"})
    try:
        with urllib.request.urlopen(request, timeout=100) as r:
            print(json.loads(r.read())["said"])
    except urllib.error.HTTPError as e:
        sys.exit(json.loads(e.read()).get("error", "error"))
    except OSError as e:
        sys.exit(f"The app does not answer: {e}")


if __name__ == "__main__":
    main()
