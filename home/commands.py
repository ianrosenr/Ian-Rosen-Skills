"""The shell commands of each chat, with their output, for the terminal panel. One file for each chat, so that the app can delete it with the chat.

An output is untrusted, can be very long and can hold a secret. So the app keeps it only after safe().
"""

import json
import re
import time
from pathlib import Path

SHOWN = 100  # the newest commands of a chat that the window gets, and that stay in its file
FIRST, LAST = 5_000, 15_000  # the characters of a text that stay: its start and its end
READ = 100_000  # what the app looks at, at each end of a longer text
FILE = 20_000_000  # bytes. A longer file loses its older commands
ESCAPE = re.compile(r"\x1b(?:\[[0-?]*[ -/]*[@-~]|\][^\x07\x1b]*(?:\x07|\x1b\\)?|[()*+#%][0-9A-Za-z]|[0-Z\\^-~])")  # colors, the place of the cursor, titles
CONTROL = re.compile(r"[\x00-\x08\x0b-\x1f\x7f-\x9f\u202a-\u202e\u2066-\u2069]")  # the last two groups change the order of the letters on the screen
KEYWORD = r"(?:token|secret|passw(?:or)?d|api[_-]?key|access[_-]?key)"
# Each repeat before a fixed word has a limit. Without it, one long line of an agent can stop the app for minutes.
SECRET = re.compile(rf"""-----BEGIN[ A-Z]{{0,40}}PRIVATE\ KEY-----[\s\S]*?(?:-----END[ A-Z]{{0,40}}PRIVATE\ KEY-----|\Z)
    | \b(?:sk-|gh[a-z]_|github_pat_|xox[a-z]-|AKIA|AIza|eyJ)[\w.-]{{8,}}
    | (?<=://)[^\s/@]{{1,300}}(?=@)
    | (?i:(?<=bearer\ )|(?<=basic\ ))[\w.~+/=-]{{8,}}
    | (?P<name>(?i:(?<![\w-])--?[\w-]{{0,40}}{KEYWORD}[\w-]{{0,40}}[\ \t]{{1,9}}|\b\w{{0,60}}{KEYWORD}\w{{0,40}}["']?[\ \t]{{0,9}}[=:][\ \t]{{0,9}}))(?:"[^"\n]+"|'[^'\n]+'|[^\s"']\S*)
    | \b(?![0-9a-f]{{40}}\b)(?=[A-Za-z]*[0-9])(?=[0-9]*[A-Za-z])[A-Za-z0-9]{{32,}}\b""", re.VERBOSE)  # 40 of 0-9a-f: the id of a commit


def clean(text):
    """The text as a terminal shows it, with no color codes. A progress line that writes over itself keeps its last state."""
    text = ESCAPE.sub("", text.replace("\r\n", "\n"))
    return CONTROL.sub("", "\n".join(line.rstrip("\r").rsplit("\r", 1)[-1] for line in text.split("\n")))


def hide(text):
    return SECRET.sub(lambda m: f"{m['name'] or ''}(hidden)", text)


def safe(text):
    """What the window can show and the app can keep, and how many characters are cut. The cut comes last: a half key would not look like a key."""
    gone = max(0, len(text) - 2 * READ)
    if gone:
        text = text[:READ] + text[-READ:]
    text = hide(clean(text)).strip("\n")
    if len(text) > FIRST + LAST:
        gone += len(text) - FIRST - LAST
        text = f"{text[:FIRST]}\n[… {gone} characters are cut here …]\n{text[-LAST:]}"
    return text, gone


def file_text(path):
    """The output that a program put in a file, or None. Of a very long one, only the end."""
    try:
        with Path(path).open("rb") as f:
            f.seek(max(0, f.seek(0, 2) - FILE))
            return f.read().decode(errors="replace")
    except OSError:
        return None


class Commands:
    """A command: {id, command, state, output, code, cut, at}. state: works, ok, failed, refused or stopped. output: None when the program did not give it."""

    def __init__(self, folder):
        self.folder, self.now = Path(folder), {}  # now: chat -> {id: command}, what the programs that are open run

    def path(self, name):
        return self.folder / f"{name}.commands"

    def start(self, name, key, command):
        text, gone = safe(command)
        data = self.now.setdefault(name, {})[key] = {"id": key, "command": text, "state": "works", "output": None, "code": None, "cut": gone, "at": time.time()}
        return self.keep(name, data)

    def end(self, name, key, state, output=None, code=None):
        """The command with its end, or None when nobody saw its start."""
        data = self.now.get(name, {}).pop(key, None)
        if not data:
            return None
        text, gone = (None, 0) if output is None else safe(output)
        return self.keep(name, {**data, "state": state, "output": text, "code": code, "cut": data["cut"] + gone})

    def close(self, name):
        """The program of the chat ended: the commands that still worked are stopped."""
        return [self.end(name, key, "stopped") for key in list(self.now.get(name, {}))]

    def keep(self, name, data):
        path = self.path(name)
        path.touch(mode=0o600)
        with path.open("a") as f:
            f.write(json.dumps(data) + "\n")
        if path.stat().st_size > FILE:
            path.write_text("".join(json.dumps(x) + "\n" for x in self.list(name)))
        return data

    def list(self, name):
        """The newest commands, in their order. The last line of a command counts."""
        try:
            lines = self.path(name).read_text().splitlines()
        except OSError:
            return []
        found = {x["id"]: x for x in map(json.loads, lines)}
        works = self.now.get(name, {})
        return [{**x, "state": "stopped"} if x["state"] == "works" and x["id"] not in works else x for x in list(found.values())[-SHOWN:]]  # the app ended before the command

    def remove(self, name):
        self.now.pop(name, None)
        self.path(name).unlink(missing_ok=True)
