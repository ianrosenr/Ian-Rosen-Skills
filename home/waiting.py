"""Where a card is in the window of shipit home, for the <state> text. It is the Python version of home/web/waiting.js. A test compares them."""
import re
from collections.abc import Iterable
from session_row import SessionRow

IS_PR = re.compile(r"(PR(?! closed)|plan PR|docs PR)")


def asks(chat):
    return bool(chat["asks"] or chat["question"])


def has_question(card):
    return bool(card.get("questions")) or card["state"] == "andon" or (card.get("conflict") or {}).get("kind") == "question" or (card.get("checkfix") or {}).get("kind") == "failed"


def card_of(chat, cards):
    """One card for each chat: the card of its id, else the PR of its branch (a work chat has no item), else the first card of its item. None: no card.
    A PR from a fork gets a chat only by the card id."""
    same = [c for c in cards if c["repo"] == chat["repo"] and not (c["pr"] and c["pr"]["fork"])]
    return (next((c for c in cards if chat["id"] == c["id"] or chat["id"].startswith(f"{c['id']}:")), None)
            or next((c for c in same if c["pr"] and chat["id"] == f"{c['repo']}:{c['pr']['branch']}"), None)
            or next((c for c in same if chat["item"] and chat["item"] == c["item"]), None))


def card_line(card, cards, chats, runs):
    mine = [c for c in chats if card_of(c, cards) is card]
    is_pr, pr = IS_PR.match(card["state"]), card["pr"]
    head = f"{card['id']} {card['name']} [{card['state']}] {card['url']}"
    head += f" ({card['order']})" if card.get("order") else ""
    wait = f"  waits for the owner: {head} {'checks ' + pr['checks'] if pr else ''} {(card.get('conflict') or card.get('checkfix') or {}).get('text', '')}".rstrip()
    if asker := next((c for c in mine if asks(c)), None):
        return f"{wait} the chat {asker['id']} asks a question"
    hold = f" On hold: {card['held']['reason']}" if card.get("held") else ""
    draft = bool(is_pr and pr and pr["draft"])
    busy = next((c for c in mine if c["busy"]), None) if is_pr else None
    if busy:
        doing = f"the chat {busy['id']} works on it"
    elif is_pr and hold and not has_question(card):
        return f"  on hold, does not wait for the owner: {head}{hold}"
    elif is_pr and pr and any(r["repo"] == card["repo"] and str(r["pr"]) == str(pr["number"]) for r in runs):
        doing = "the agents correct it"
    else:
        doing = "the agents work on it" if card.get("works") else ""
    if busy and hold and not has_question(card):
        return f"  works: {head} {doing}{hold}"
    if draft and card.get("conflict", {}).get("kind") != "question" and card.get("checkfix", {}).get("kind") != "failed":  # a draft never waits for a merge
        return f"  works: {head} {doing}{hold}" if doing else f"  draft PR, not ready yet: {head} checks {pr['checks']}{hold}"
    return f"{wait} {doing}".rstrip() + hold


def chats_alone(cards, chats, sessions: Iterable[SessionRow] = ()):
    """The chats that ask, and are not on the line of a card or of a planning session. A card takes one chat."""
    shown = [next((c for c in chats if asks(c) and card_of(c, cards) is card), None) for card in cards]
    hidden = {s["chat"] for s in sessions}
    return [c for c in chats if asks(c) and c not in shown and c["id"] not in hidden]
