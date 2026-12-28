"""The logins of Claude and Codex: is the owner signed in, and a new sign-in. The installed program does each step.

This logic follows Infinitary (claudeAuth.ts), MIT: LICENSE-infinitary.
"""

import json
import re
import subprocess
import threading

from programs import NAMES, clean_env, find

LOGIN = {"claude": ["auth", "login", "--claudeai"], "codex": ["login"]}
LOGIN_MINUTES = 5
LINK = re.compile(r"https://[^\s\x1b]+")


def status(name):
    """{installed, signed_in, plan}. signed_in is None when the program gave no clear answer: that is not a sign-out."""
    path = find(name)
    if not path:
        return {"installed": False, "signed_in": False, "plan": ""}
    try:
        args = ["auth", "status", "--json"] if name == "claude" else ["login", "status"]
        r = subprocess.run([path, *args], stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=20, env=clean_env())
    except (OSError, subprocess.TimeoutExpired):
        return {"installed": True, "signed_in": None, "plan": ""}
    return {"installed": True, **(read_claude(r.stdout) if name == "claude" else read_codex(r.stdout + r.stderr))}


def read_claude(text):
    try:
        said = json.loads(text)
        signed_in = said.get("loggedIn")
    except (ValueError, AttributeError):
        return {"signed_in": None, "plan": ""}
    return {"signed_in": signed_in if isinstance(signed_in, bool) else None, "plan": str(said.get("subscriptionType") or "")}


def read_codex(text):
    if "Not logged in" in text:
        return {"signed_in": False, "plan": ""}
    m = re.search(r"Logged in using (.+)", text)
    return {"signed_in": True if m else None, "plan": m[1].strip() if m else ""}


class Logins:
    """The sign-ins that run now. changed: called with (name, {running, link, error}) at each step."""

    def __init__(self, changed):
        self.changed, self.running, self.lock = changed, {}, threading.Lock()

    def start(self, name):
        path = find(name)
        if not path:
            raise ValueError(f"{NAMES[name]} is not installed on this Mac")
        with self.lock:
            if name in self.running:
                return
            p = subprocess.Popen([path, *LOGIN[name]], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, env=clean_env())
            self.running[name] = p
        self.changed(name, {"running": True, "link": "", "error": ""})
        threading.Thread(target=self.follow, args=(name, p), daemon=True).start()

    def follow(self, name, p):
        """The program opens the browser itself. Its link is only for a browser that did not open."""
        timer = threading.Timer(LOGIN_MINUTES * 60, p.kill)
        timer.daemon = True
        timer.start()
        for line in p.stdout:
            link = LINK.search(line)
            if link and not re.match(r"https?://(localhost|127\.0\.0\.1)", link[0]):
                self.changed(name, {"running": True, "link": link[0], "error": ""})
        p.wait()
        timer.cancel()
        with self.lock:
            self.running.pop(name, None)
        ok = status(name)["signed_in"]  # the exit code is no proof
        self.changed(name, {"running": False, "link": "", "error": "" if ok else "The sign-in did not finish. Try again."})

    def code(self, name, code):
        """The code that the browser shows, when it cannot return to the program by itself."""
        p = self.running.get(name)
        if not p:
            raise ValueError("No sign-in runs now")
        p.stdin.write(code.strip() + "\n")
        p.stdin.flush()

    def stop(self):
        for p in list(self.running.values()):
            p.terminate()
