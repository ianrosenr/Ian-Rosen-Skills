"""Where a card is in the window of shipit home, for the <state> text. It is the Python version of home/web/waiting.js. A test compares them."""
import re

IS_PR = re.compile(r"(PR(?! closed)|plan PR|docs PR)")


def asks(chat):
    return bool(chat["asks"] or chat["question"])


def has_question(card):
    return bool(card.get("questions")) or card["state"] == "andon" or (card.get("conflict") or {}).get("kind") == "question"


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
    wait = f"  waits for the owner: {head} {'checks ' + pr['checks'] if pr else ''} {card['conflict']['text'] if card.get('conflict') else ''}".rstrip()
    if asker := next((c for c in mine if asks(c)), None):
        return f"{wait} the chat {asker['id']} asks a question"
    if card.get("held") and has_question(card):
        return f"{wait} On hold: {card['held']['reason']}"
    if is_pr and card.get("held"):
        return f"  on hold, does not wait for the owner: {head} On hold: {card['held']['reason']}"
    if is_pr and (busy := next((c for c in mine if c["busy"]), None)):
        return f"  works: {head} the chat {busy['id']} works on it"
    if is_pr and pr and any(r["repo"] == card["repo"] and str(r["pr"]) == str(pr["number"]) for r in runs):
        return f"  works: {head} the agents correct it"
    return wait


def chats_alone(cards, chats):
    """The chats that ask, and are not on the line of a card. A card takes one chat."""
    shown = [next((c for c in chats if asks(c) and card_of(c, cards) is card), None) for card in cards]
    return [c for c in chats if asks(c) and c not in shown]
