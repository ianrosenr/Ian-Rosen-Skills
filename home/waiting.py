"""Where a card is in the window of shipit home, for the <state> text. It is the Python version of home/web/waiting.js. A test compares them."""
import re
from collections.abc import Iterable
from session_row import SessionRow

IS_PR = re.compile(r"(PR(?! closed)|plan PR|docs PR)")


def asks(chat):
    return bool(chat["asks"] or chat["question"])


def has_question(card):
    return bool(card.get("questions")) or card["state"] == "andon" or (card.get("conflict") or {}).get("kind") == "question" or (card.get("checkfix") or {}).get("kind") == "failed"


def on_pr(chat, repo, number):
    """True when the chat works on this PR, or asks about it, by the PR number that it gives (work_pr.py). Also a PR of another branch."""
    return chat["repo"] == repo and chat.get("pr") == number


def card_of(chat, cards):
    """One card for each chat: the card of its id, else its PR, else the PR of its branch (a work chat has no item), else the first card of its item.
    None: no card. A PR from a fork gets a chat only by the card id."""
    same = [c for c in cards if c["repo"] == chat["repo"] and not (c["pr"] and c["pr"]["fork"])]
    return (next((c for c in cards if chat["id"] == c["id"] or chat["id"].startswith(f"{c['id']}:")), None)
            or next((c for c in cards if c["pr"] and not c["pr"]["fork"] and on_pr(chat, c["pr"].get("repo") or c["repo"], c["pr"]["number"])), None)
            or next((c for c in cards if c["pr"] and not c["pr"]["fork"] and chat["repo"] == (c["pr"].get("repo") or c["repo"])
                     and chat["id"] == f"{chat['repo']}:{c['pr']['branch']}"), None)
            or next((c for c in same if chat["item"] and chat["item"] == c["item"]), None))


def conflict_why(card):
    """The words for a conflict that no agent corrects now. "": no conflict."""
    conflict = (card.get("conflict") or {}).get("kind") in ("failed", "off") or (card["pr"] or {}).get("conflict")
    return "the app does not correct its conflict with main" if conflict else ""


def not_ready(card):
    """(part, why) of a PR that no agent works on, and that the owner cannot merge now. None: the owner can merge it. card["works"] says that the app corrects it."""
    kind, fix, pr = (card.get("conflict") or {}).get("kind"), (card.get("checkfix") or {}).get("kind"), card["pr"] or {}
    if kind == "later":
        return "Working", "the app corrects its conflict after a usage limit"
    if card.get("away"):
        return "Tasks", "its repo is not in the window"
    if fix == "later":
        return "Working", "the app corrects its failed check after a usage limit"
    if fix == "wait":
        return "Working", "GitHub does not say yet why its check failed"
    if why := " · ".join(x for x in (conflict_why(card), "a check failed" if pr.get("checks") == "failed" else "") if x):
        return "Tasks", why
    if pr.get("checks") == "running":
        return "Working", "checks run"
    return None if pr and pr["conflict"] is not None else ("Working", "conflict not known yet")


def place(card, cards, chats, runs):
    """(part, chat, why) of a card: the one place where the window shows it. "Row": a row of its repo or of its run shows it under Working."""
    mine = [c for c in chats if card_of(c, cards) is card]
    asker = next((c for c in mine if asks(c)), None)
    is_pr, pr = IS_PR.match(card["state"]), card.get("pr")
    if asker or has_question(card):
        return "Questions", asker, ""
    if not is_pr and not pr:
        return "Tasks", None, ""
    if busy := next((c for c in mine if c["busy"]), None):
        return "Working", busy, ""
    if card.get("works"):
        return "Row", None, ""
    if card.get("held"):
        return "Working", None, ""
    if pr and any(r["repo"] == pr.get("repo", card["repo"]) and str(r["pr"]) == str(pr["number"]) for r in runs):
        return "Row", None, ""
    if not is_pr:
        return "Tasks", None, ""
    comes = (card.get("conflict") or {}).get("kind") == "later" or (card.get("checkfix") or {}).get("kind") in ("later", "wait")
    if pr and pr["draft"] and not comes:  # a draft that the app will correct is under Working, with that reason
        stuck = pr.get("stuck")  # None: not a draft of shipit, or the owner set it back
        why = "" if stuck is None else " · ".join(x for x in (conflict_why(card), stuck) if x)
        return ("Tasks", None, why) if why else ("Drafts", None, "")
    part, why = not_ready(card) or ("PRs", "")
    return part, None, why


def card_line(card, cards, chats, runs):
    part, chat, why = place(card, cards, chats, runs)
    pr = card["pr"]
    head = f"{card['id']} {card['name']} [{card['state']}] {card['url']}"
    head += f" ({card['order']})" if card.get("order") else ""
    wait = f"  waits for the owner: {head} {'checks ' + pr['checks'] if pr else ''} {(card.get('conflict') or card.get('checkfix') or {}).get('text', '')}".rstrip()
    hold = f" On hold: {card['held']['reason']}" if card.get("held") else ""
    if part == "Questions":
        if chat:
            return f"{wait} the chat {chat['id']} asks a question"
        busy = next((c for c in chats if c["busy"] and card_of(c, cards) is card), None)
        doing = f"the chat {busy['id']} works on it" if busy else "the agents work on it" if card.get("works") else ""
        return f"{wait} {doing}".rstrip() + hold
    if part == "Drafts":
        return f"  draft PR, not ready yet: {head} checks {pr['checks']}{hold}"
    if part == "Row":
        return f"  works: {head} {'the agents work on it' if card.get('works') else 'the agents correct it'}{hold}"
    if part == "Working":
        if chat:
            return f"  works: {head} the chat {chat['id']} works on it{hold}"
        if hold:
            return f"  on hold, does not wait for the owner: {head}{hold}"
        return f"  works: {head} {why}"
    return f"{wait} {why}".rstrip() + hold


def represented(cards, repo, item):
    return any((IS_PR.match(c["state"]) or c["pr"]) and (
        (c["repo"] == repo and c["item"] == item)
        or (c["pr"] and c["pr"].get("repo", c["repo"]) == repo and f"pr-{c['pr']['number']}" == item)
    ) for c in cards)


def chats_alone(cards, chats, sessions: Iterable[SessionRow] = ()):
    """The chats that ask, and are not on the line of a card or of a planning session. A card takes one chat."""
    shown = [next((c for c in chats if asks(c) and card_of(c, cards) is card), None) for card in cards]
    hidden = {s["chat"] for s in sessions}
    return [c for c in chats if asks(c) and c not in shown and c["id"] not in hidden]
