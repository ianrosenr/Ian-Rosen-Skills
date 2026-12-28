"""Where a card is in the window of shipit home, for the <state> text. It is the Python version of home/web/waiting.js. A test compares them."""
import re

IS_PR = re.compile(r"(PR(?! closed)|plan PR|docs PR)")


def asks(chat):
    return bool(chat["asks"] or chat["question"])


def belongs(chat, card):
    """A work chat has its branch name in its id, and no item."""
    branch = card["pr"] and f"{card['repo']}:{card['pr']['branch']}"
    return chat["repo"] == card["repo"] and bool(chat["item"] and chat["item"] == card["item"] or chat["id"] == branch)


def card_line(card, chats, runs):
    mine = [c for c in chats if belongs(c, card)]
    is_pr, pr = IS_PR.match(card["state"]), card["pr"]
    head = f"{card['id']} {card['name']} [{card['state']}] {card['url']}"
    wait = f"  waits for the owner: {head} {'checks ' + pr['checks'] if pr else ''} {card['conflict']['text'] if card.get('conflict') else ''}".rstrip()
    if asker := next((c for c in mine if asks(c)), None):
        return f"{wait} the chat {asker['id']} asks a question"
    if is_pr and (busy := next((c for c in mine if c["busy"]), None)):
        return f"  works: {head} the chat {busy['id']} works on it"
    if is_pr and pr and any(r["repo"] == card["repo"] and str(r["pr"]) == str(pr["number"]) for r in runs):
        return f"  works: {head} the agents correct it"
    return wait


def chats_alone(cards, chats):
    """The chats that ask, and have no card."""
    return [c for c in chats if asks(c) and not any(belongs(c, card) for card in cards)]
