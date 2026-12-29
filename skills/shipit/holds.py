"""The holds of a repo: the PRs that must not merge until their hold ends. This file owns the form of `.git/shipit/holds.json` and the match of a hold.

shipit home writes it for the lead agent (home/held.py). shipit reads it at the moment of each merge.
The file is {"holds": [...]}. A hold has `reason`, and what it is on: `pr` (a number), or for a PR that is not there yet `item` (T-<n>) or `branch`.
`after` is the address of a PR that must merge first, or "".
"""

import json
import re

from run_record import write_json

ITEM = re.compile(r"t-(\d+)-")  # the branch of the build of an item


def file(common):
    return common / "shipit" / "holds.json"


def load(common):
    """All holds. A damaged file is an error: it must not read as "no hold"."""
    path = file(common)
    return json.loads(path.read_text())["holds"] if path.exists() else []


def save(common, holds):
    file(common).parent.mkdir(exist_ok=True)
    write_json(file(common), {"holds": holds})


def match(hold, number=0, branch="", item="", fork=False):
    """True when the hold is on this PR or building item. A hold that knows its PR matches only that number.
    A PR from a fork names no item and no branch of this repo."""
    if number and hold.get("pr"):
        return int(number) == hold["pr"]
    if fork:
        return False
    if branch and branch == hold.get("branch"):
        return True
    named = ITEM.match(branch)
    return bool(hold.get("item")) and hold["item"] in (item, f"T-{named[1]}" if named else "")


def find(common, **target):
    """The hold on a PR or item (the words of match()), or None."""
    return next((h for h in load(common) if match(h, **target)), None)


def said(hold):
    return f"on hold: {hold['reason']}"
