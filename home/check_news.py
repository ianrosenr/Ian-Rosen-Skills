"""Tells a work chat how the checks of its PR ended: one time for each commit. The build of the chat does not wait for them.

The record of the chat (chats.json) has `watch`: {pr, told: the last commit that the chat heard of, after: the end of its build}. So it works also after a restart of the app.
"""

import time

import drafts


def inside(text):
    """A text for a <build> or <checks> block. It has no tag, so it cannot close the block."""
    return text.replace("<", "\\u003c")


def watch(chats, chat, number):
    """The build of the chat ended with this PR."""
    old = chats.all[chat].get("watch") or {}
    chats.update(chat, watch={"pr": number, "told": old.get("told", "") if old.get("pr") == number else "", "after": time.time()})


def tell(chats, repos):
    for chat, c in list(chats.all.items()):
        seen, repo = c.get("watch"), repos.get(c.get("repo"))
        if not seen or c.get("build") or not repo or repo.read <= seen["after"]:  # an older read can show the commit before the build
            continue
        p = next((p for p in repo.prs or [] if p["number"] == seen["pr"]), None)
        if not p or p["headRefOid"] == seen["told"] or (failed := drafts.checks_end(repo.folder, p["statusCheckRollup"])) is None:
            continue
        said = f"[shipit] The checks of PR #{p['number']} {'failed' if failed else 'passed'}."
        facts = f"<checks>\ncommit: {p['headRefOid']}\nurl: {p['url']}\nfailed: {inside(', '.join(failed)) or 'none'}\n</checks>"
        try:
            chats.send(chat, said, "event", facts)
        except ValueError:  # for example, the program is not there. The next look tries again
            continue
        chats.update(chat, watch={**seen, "told": p["headRefOid"]})
