"""The holds in shipit home: the lead agent sets and ends them, some end by themselves, and each look shows them.

skills/shipit/holds.py owns the file and the match. A hold changes nothing on GitHub: here `gh` only reads.
"""

import json
import re
import subprocess
import threading
import time
from pathlib import Path

import holds
import work_md
from builds import MODE as WORK
from plan_md import parse_plan
from run_record import read_json
from wave_report import PULL
from work import place

LOCK = threading.Lock()  # one change of a holds file at a time
ENDED = ("MERGED", "CLOSED")


def gh(*args):
    """The JSON that GitHub gives, or None when it gives no answer."""
    try:
        r = subprocess.run(["gh", *args], stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=30)
        return json.loads(r.stdout) if r.returncode == 0 else None
    except (OSError, ValueError, subprocess.TimeoutExpired):
        return None


def state_of(url):
    """OPEN, MERGED or CLOSED, or "" when GitHub does not say."""
    said = gh("pr", "view", url, "--json", "state")
    return said.get("state", "") if isinstance(said, dict) else ""


def address(repo, number):
    return f"https://github.com/{repo.github}/pull/{number}"


def repo_at(repos, url):
    """The repo of the folder that has the PR with this address, or None."""
    pull = PULL.search(url)
    return next((r for r in repos.values() if r.github.lower() == pull[1].lower()), None) if pull else None


def built_for(plan_repo, item, pr):
    """True when this PR of another repo is the build of an item of the plan in plan_repo. build.py writes that line in the PR, as wave.py reads it."""
    title_or_branch = pr.get("title", "").startswith(f"{item}:") or item_of(pr.get("headRefName", "")) == item
    return title_or_branch and not pr.get("isCrossRepository", True) and f"plan.md is in {plan_repo.github}." in (pr.get("body") or "")


def item_of(branch):
    named = holds.ITEM.match(branch)
    return f"T-{named[1]}" if named else ""


# ------------------------------------------------------------ what a hold is on


def of_pr(repo, number):
    p = next((p for p in repo.prs or [] if p["number"] == number), None)
    branch = p["headRefName"] if p and not p.get("isCrossRepository", True) else ""
    return repo, {"pr": number, "branch": branch, "item": item_of(branch)}


def of_work_chat(repo, chat_id, chat):
    """The branch that the work chat pushes, and its PR when it has one."""
    folder = Path(chat["cwd"])
    branch, number = folder.name, ""
    if folder.is_dir():
        run = place(folder)
        state, known = read_json(run / "state.json") or {}, read_json(run / "work.json") or {}
        text = run / "instructions.md"
        branch = state.get("push") or known.get("push") or branch
        number = state.get("pr") or known.get("pr") or (work_md.pr(text.read_text()) if text.exists() else "")
    return repo, {"pr": int(number) if number else 0, "branch": branch, "item": "", "chat": chat_id}


def target(repos, chats, looks, word):
    """(the repo, what the hold is on) for a PR address, <repo>:<item>, the id of a card or the id of a work chat."""
    if url := PULL.fullmatch(word.rstrip("/")):
        repo = repo_at(repos, url[0])
        if not repo:
            raise ValueError("The repo of this PR is not in your folder")
        return of_pr(repo, int(url[2]))
    name, _, item = word.partition(":")
    if name not in repos or not item:
        raise ValueError(f"Name a PR by its address, or an item as <repo>:<item>. The repos: {', '.join(repos)}")
    repo = repos[name]
    card = next((c for look in looks for c in look["cards"] if c["id"] == word), None)
    if card and (pull := PULL.search(card["url"])):
        there = repo_at(repos, pull[0])  # an item can build in another repo, and the number of its PR is of that repo
        if not there:
            raise ValueError("The repo of this PR is not in your folder")
        repo_there, on = of_pr(there, int(pull[2]))
        return repo_there, on if there is repo else {**on, "item": ""}
    if (chat := chats.get(word)) and chat["mode"] == WORK:
        return of_work_chat(repo, word, chat)
    item = card["item"] if card else item
    if number := re.fullmatch(r"pr-(\d+)", item):
        return of_pr(repo, int(number[1]))
    planned = next((i for c in parse_plan(repo.plan()) for i in c["items"] if i["id"] == item), None)
    if not planned and not card:
        raise ValueError(f"No item and no work chat {word}. `act.py state` and `act.py chats` show them")
    other = (planned or {}).get("repo") or ""
    other = other.split("/")[-1]
    if other == (repo.github.split("/")[-1] or repo.name):
        other = ""
    there = repos.get(other) if other else repo
    prs = (there.prs or []) if there else []
    if pull := next((p for p in prs if (built_for(repo, item, p) if other else not p.get("isCrossRepository", True) and item_of(p["headRefName"]) == item)), None):
        repo_there, on = of_pr(there, pull["number"])
        return repo_there, {**on, "item": ""} if other else on
    if planned and planned["done"]:
        raise ValueError(f"{item} is merged, so there is nothing to hold")
    return repo, {"pr": 0, "branch": "", "item": item, **({"in": other} if other else {})}


def same(a, b):
    """True when two holds are on one target. A closed hold is only on its PR."""
    if a.get("closed") or b.get("closed"):
        return bool(a.get("pr")) and a.get("pr") == b.get("pr")
    return any(holds.match(x, number=y.get("pr"), branch=y.get("branch", ""), item=y.get("item", "")) for x, y in ((a, b), (b, a)))


# ------------------------------------------------------------ set and end


def put(repos, chats, looks, word, reason, after=""):
    """Hold a target. A second hold on it replaces the reason and the PR to merge first."""
    reason, after = " ".join(reason.split()), after.strip().rstrip("/")
    if not reason:
        raise ValueError("The hold needs a reason")
    repo, on = target(repos, chats, looks, word)
    if on["pr"] and not any(p["number"] == on["pr"] for p in repo.prs or []) and state_of(address(repo, on["pr"])) in ENDED:
        raise ValueError(f"PR {on['pr']} is not open any more, so there is nothing to hold")
    if after and not PULL.fullmatch(after):
        raise ValueError("The PR that must merge first is the full address of a PR")
    if after and on["pr"] and after.lower() == address(repo, on["pr"]).lower():
        raise ValueError("A PR cannot wait for its own merge")
    with LOCK:
        old = holds.load(repo.common)
        known = {k: v for h in old if same(h, on) for k, v in h.items() if k in ("pr", "branch", "item", "chat") and v}
        new = {**known, **{k: v for k, v in on.items() if v}, "target": word, "reason": reason, "after": after, "at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), "id": time.time_ns()}
        holds.save(repo.common, [*(h for h in old if not same(h, on)), new])
    return f"{word} is on hold. It does not show as ready, and no automatic merge merges it. `act.py release` ends the hold."


def release(repos, chats, looks, word):
    repo = repos.get(word.partition(":")[0])
    on = next((h for h in holds.load(repo.common) if h["target"] == word and not h.get("closed")), None) if repo else None  # the plan can have no such item any more
    if not on:
        repo, on = target(repos, chats, looks, word)
    with LOCK:
        old = holds.load(repo.common)
        left = [h for h in old if not same(h, on)]
        if len(left) == len(old):
            raise ValueError(f"No hold on {word}. `act.py state` shows the holds")
        holds.save(repo.common, left)
    return f"The hold on {word} ended."


def tidy(repo, repos):
    """End each hold whose own PR is merged, or whose PR to merge first is merged. Close the hold of a PR that was closed: the PR can open again.
    Note the PR of a hold that had none, and move the hold to the repo of that PR. No answer of GitHub ends nothing."""
    for hold in holds.load(repo.common):
        if not repo.github:
            continue
        there = repos.get(hold["in"]) if hold.get("in") else repo  # where the PR is
        over, found, closed = bool(hold["after"]) and state_of(hold["after"]) == "MERGED", 0, bool(hold.get("closed"))
        branch = ""
        if not over and hold.get("pr"):
            if any(p["number"] == hold["pr"] for p in repo.prs or []):
                closed = False  # open, or open again
            else:
                state = state_of(address(repo, hold["pr"]))
                over, closed = state == "MERGED", state == "CLOSED" or (closed and state != "OPEN")
        elif not over and there and there.github:
            ours = lambda p: built_for(repo, hold["item"], p) if hold.get("in") else holds.match(hold, branch=p["headRefName"], fork=p.get("isCrossRepository", True))
            pull = next((p for p in there.prs or [] if ours(p)), None)
            if not pull:  # it can be merged or closed already, after the hold began
                fields = "number,title,body,state,headRefName,createdAt,isCrossRepository"
                every = gh("pr", "list", "--repo", there.github, "--state", "all", "--limit", "100", "--json", fields) or []
                ended = [p for p in every if p.get("state") in ENDED and p.get("createdAt", "") >= hold["at"] and ours(p)]
                over = any(p["state"] == "MERGED" for p in ended)
                pull, closed = (ended[0], True) if ended and not over else (None, closed)
            if pull:
                found, branch = pull["number"], pull["headRefName"] if hold.get("in") else hold.get("branch", "")
        if over or found or closed != bool(hold.get("closed")):
            change(repo, there, hold, over, found, branch, closed)


def change(repo, there, hold, over, found, branch, closed):
    """Write what tidy() saw of one hold."""
    with LOCK:  # the lead agent can have replaced this hold in this time: then its id is another one
        now = holds.load(repo.common)
        if not any(h["id"] == hold["id"] for h in now):
            return
        new = {k: v for k, v in hold.items() if k not in ("closed", "in")}
        new.update({"closed": True} if closed else {}, **({"pr": found} if found else {}))
        if found and hold.get("in"):  # first the new place, then the old one: the hold is never in no file
            new.update(item="", branch=branch)
            holds.save(there.common, [*(h for h in holds.load(there.common) if h.get("pr") != found), new])
        kept = [] if over or (found and hold.get("in")) else [{**new, **({"in": hold["in"]} if hold.get("in") and not found else {})}]
        holds.save(repo.common, [x for h in now for x in (kept if h["id"] == hold["id"] else [h])])


# ------------------------------------------------------------ what the owner and the lead agent see


def shown(hold):
    return {"reason": hold["reason"], "after": hold["after"]}


def on_card(card, repos):
    """The hold on the PR or item of a card, or None. The PR of a card can be in another repo than the card: its number is of that repo."""
    repo = repos[card["repo"]]
    pr, pull = card["pr"] or {}, PULL.search(card["url"])
    number = pr.get("number") or (int(pull[2]) if pull else 0)
    branch, fork = pr.get("branch", ""), pr.get("fork", False)
    if not pull or not repo.github or pull[1].lower() == repo.github.lower():
        return next((h for h in holds.load(repo.common) if holds.match(h, number, branch, card["item"], fork)), None)
    there = repo_at(repos, pull[0])
    found = holds.find(there.common, number=number, branch=branch, fork=fork) if there else None
    return found or next((h for h in holds.load(repo.common) if not h.get("pr") and holds.match(h, item=card["item"])), None)


def mark(looks, repos, chats):
    """Give `held` to each card and row with a hold. look["held"]: the work chats with a hold. repos: {name: repo}, in the order of looks."""
    for look, repo in zip(looks, repos.values()):
        found = holds.load(repo.common)
        for card in look["cards"]:
            if hold := on_card(card, repos):
                card["held"] = shown(hold)
        for row in look["rows"]:
            number = re.fullmatch(r"pr-(\d+)", row["item"])
            if hold := next((h for h in found if holds.match(h, int(number[1]) if number else 0, item=row["item"])), None):
                row["held"] = shown(hold)
        look["held"] = {chat: shown(h) for h in found if not h.get("closed") for chat, c in list(chats.items())
                        if c["mode"] == WORK and c["repo"] == look["name"] and (chat == h.get("chat") or holds.match(h, branch=Path(c["cwd"]).name))}
    return looks


def lines(repo):
    """Each hold of a repo, for the <state> of the lead agent."""
    return [f"  hold: {h['target']} On hold: {h['reason']}" + (f" (ends by itself after {h['after']} is merged)" if h["after"] else "") for h in holds.load(repo.common) if not h.get("closed")]
