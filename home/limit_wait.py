"""A chat whose turn a usage limit stopped goes on by itself.

The record of the chat (chats.json) keeps the wait: {id, at, sent, did}. sent: the messages of the stopped turns. did: such a turn gave a text or used a tool.
So the wait stays after a restart of the app. The loop of the app looks at the wall clock, so it is also right after the Mac slept.
A message of the owner or of the lead agent ends the wait, and so do Stop, Clear and End.
"""

import threading
import time
import uuid

import providers
import usage_limits
from chosen import at, level_of
from programs import NAMES

SOONEST = 5 * 60  # seconds after a failure before the next start, also when the program gives a past time
REST = 30  # seconds that a chat gets to end its turn after a usage limit. Later, the loop of the app tries again
MOVED = "Your messages stay here. The agent starts a new conversation, and it gets the last messages of this chat"
CONTINUE = """[shipit home] A usage limit stopped your work. Look at what is done, for example with `git status` and the files.
Then continue the work. Do nothing two times."""


class LimitWait:
    def __init__(self, chats):
        self.chats = chats

    def add(self, chat, sent, did, said):
        """A turn ended with the usage limit. The caller has the lock of the chats. said: the error of the program.
        The wait is in the record at once, so a message of the owner ends it also while the thread reads the usage."""
        old = self.chats.all[chat].get("wait") or {"sent": [], "did": False}
        wait = {"id": uuid.uuid4().hex, "at": time.time() + SOONEST, "did": old["did"] or did,
                "sent": old["sent"] + [[entry, text, [f.name for f in files]] for entry, text, files in sent]}
        self.chats.update(chat, wait=wait)
        self.chats.tell_about(chat)  # the window shows Stop for a chat that waits
        threading.Thread(target=self.plan, args=(chat, wait, said), daemon=True).start()

    def did(self, chat):
        """A turn during the wait gave a text or used a tool: the waiting messages can be done now, so the app does not send them again."""
        if wait := self.chats.all[chat].get("wait"):
            self.chats.update(chat, wait={**wait, "did": True})

    def cancel(self, chat):
        if self.chats.all.get(chat, {}).pop("wait", None):
            self.chats.save()
            self.chats.tell_about(chat)

    def current(self, chat, wait):
        """The wait of a chat as it is now, or None when it ended or a newer one replaced it."""
        found = self.chats.all.get(chat, {}).get("wait")
        return found if found and found["id"] == wait["id"] else None

    def plan(self, chat, wait, said):
        """With `auto` and a free provider, go on at once. Else write when the chat goes on.
        This runs in its own thread: the numbers of the usage come from the programs, and that can wait."""
        chats = self.chats
        if not (c := chats.all.get(chat)):
            return
        old, model, mode = c["provider"], c.get("model") or chats.default(chat), c["mode"]
        end = providers.adapter(old).limit_end(c["session"], said)
        until = usage_limits.mark_full(old, model, end and max(end, time.time() + SOONEST))  # builds read it too. A past time would let two full providers swap with no end
        chats.chosen.read()
        auto = chats.chosen.auto()
        if auto and chats.chosen.after(old, mode):
            stop = time.monotonic() + REST
            while not self.go(chat, wait) and time.monotonic() < stop:
                time.sleep(0.2)
            return
        others = [p for p in NAMES if auto and p != old and chats.chosen.full(p, providers.model(level_of(mode), p))]
        ends = [t for t in (until, *(chats.chosen.free_at(p, providers.model(level_of(mode), p)) for p in others)) if t]
        when = max(min(ends), time.time() + SOONEST)
        names = " and ".join(NAMES[p] for p in (old, *others))
        alone = ", and no other provider can run now (docs/providers.md)" if auto else ""
        reached = f"{names} reached {'their usage limits' if others else 'its usage limit' + alone}."
        with chats.lock:
            if now := self.current(chat, wait):
                chats.update(chat, wait={**now, "at": when})
                chats.entry(chat, "note", f"{reached} {'The first limit' if others else 'The limit'} starts again at {at(when)}. The chat goes on by itself then.")

    def look(self):
        """Go on in each chat whose time came. The loop of the app calls it."""
        with self.chats.lock:
            due = [(chat, c["wait"]) for chat, c in self.chats.all.items() if c.get("wait") and time.time() >= c["wait"]["at"] and not self.busy(chat)]
        for chat, wait in due:
            threading.Thread(target=self.resume, args=(chat, wait), daemon=True).start()

    def resume(self, chat, wait):
        self.chats.chosen.read()  # an old answer can still say that the provider is full
        self.go(chat, wait)

    def busy(self, chat):
        live = self.chats.live.get(chat)
        return bool(live and (live["busy"] or live["asks"] or live.get("sending")))

    def go(self, chat, wait):
        """Send the waiting messages again, or tell the agent to continue. False: the chat works now, so try again later."""
        chats = self.chats
        with chats.lock:
            if not (wait := self.current(chat, wait)):
                return True
            if self.busy(chat) or chats.gate():  # gate: a new version waits, and no new answer starts
                return False
            sent = [(entry, text, [chats.images(chat) / n for n in names]) for entry, text, names in wait["sent"]]
            again = bool(sent) and not wait["did"]
            old, (why, new) = chats.all[chat]["provider"], chats.full_why(chat)
            self.cancel(chat)
            if new:
                how = "with your last message" if again else "and it continues the work"
                chats.move(chat, new, f"{NAMES[old]} {why}, so this chat uses {NAMES[new]} from now on. {MOVED} now, {how}.", True if again else "stopped")
            else:
                chats.entry(chat, "event", f"The usage limit is over. The app {'sends your last message again' if again else 'tells the agent to continue its work'}.")
            try:
                live = chats.live.get(chat)
                if live and live["deaf"]:
                    chats.live.pop(chat).pop("client").close()
                    chats.stop_commands(chat)
                    live = None
                live = live or chats.open(chat)
                carry = chats.earlier(chat, sent[0][0] if again else None) if chats.all[chat].get("carry") else ""
                live["sent"], live["used"] = sent if again else [], time.time()
                chats.busy(chat, True)
                texts = [text for _, text, _ in sent] if again else [CONTINUE]
                live["client"].send("\n\n".join(x for x in (carry, *texts) if x), [f for *_, files in sent if again for f in files])
                chats.update(chat, carry=False)
            except ValueError as e:
                chats.busy(chat, False)
                chats.entry(chat, "note", f"The {NAMES[chats.all[chat]['provider']]} agent did not get your last message: {e}. Send it again.")
        return True
