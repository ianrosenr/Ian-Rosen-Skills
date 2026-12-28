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
UNSEEN = re.compile(CONTROL.pattern[:-1] + r"\u061c\u200e\u200f]")  # CONTROL, and the three marks that also change the order
# Escape codes and unseen characters: they can cut a secret in two. Title codes (ESC ]) are not here on purpose: their text can hold a real command.
SKIPPED = re.compile(r"\x1b(?:\[[0-?]*[ !#$*]?[@-Z^-~]|[()*+#%][0-9A-Za-z]|[0-Z^-~])|" + UNSEEN.pattern)
KEYWORD = r"(?:token|secret|passw(?:or)?d|(?<=[_-])pass(?![a-z])|api[_-]?key|access[_-]?key)"  # pass: only as in DB_PASS, not "70 passed"
KEY = r"-----BEGIN[ A-Z]{0,40}PRIVATE\ KEY-----[\s\S]*?(?:-----END[ A-Z]{0,40}PRIVATE\ KEY-----|\Z)"
PRIVATE_KEY = re.compile(KEY, re.VERBOSE)  # hidden before SECRET: a name with a value must not take the first line of a key away
# Each repeat before a fixed word has a limit. Without it, one long line of an agent can stop the app for minutes.
SECRET = re.compile(rf"""\b(?:sk-|gh[a-z]_|github_pat_|xox[a-z]-|AKIA|AIza|eyJ)[\w.-]{{8,}}
    | (?<=://)[^\s/@]{{1,300}}(?=@)
    | (?<=://)[^\s/@:"'\[]{{1,100}}:(?!\d{{1,5}}[/?#])[^\s@"']{{1,200}}(?=@)  # a password with a / in it. Digits before a / are a port
    | (?i:(?<=bearer\ )|(?<=basic\ ))[\w.~+/=-]{{8,}}
    | (?P<name>(?i:(?<![\w-])--?[\w-]{{0,40}}{KEYWORD}[\w-]{{0,40}}[\ \t]{{1,9}}|\b[\w-]{{0,60}}{KEYWORD}[\w-]{{0,40}}(?:\\?["'])?[\ \t]{{0,9}}[=:][\ \t]{{0,9}}))
      (?: \\"[^\n]{{0,4000}}?\\"                      # in a quoted JSON text: \"value\"
        | "(?:\\.|[^"\\\n]){{0,4000}}"
        | '[^'\n]{{0,4000}}'
        | "(?![\s;,)\]}}])(?:\\[\s\S]|[^"\\]){{0,4000}}"  # a value that ends on a later line
        | '(?![\s;,)\]}}])[^']{{0,4000}}'
        | \\?["'](?![\s;,)\]}}])[^\n]+                   # no end quote: the rest of the line
        | [^\s"']\S* )
    | \b(?![0-9a-f]{{40}}\b)(?=[A-Za-z]*[0-9])(?=[0-9]*[A-Za-z])[A-Za-z0-9]{{32,}}\b""", re.VERBOSE)  # 40 of 0-9a-f: the id of a commit


def clean(text):
    """The text as a terminal shows it, with no color codes. A progress line that writes over itself keeps its last state."""
    text = ESCAPE.sub("", text.replace("\r\n", "\n"))
    return CONTROL.sub("", "\n".join(line.rstrip("\r").rsplit("\r", 1)[-1] for line in text.split("\n")))


def visible(text):
    """A command with nothing removed: the owner must see what ran. A character that can hide a part of it shows as its code."""
    return UNSEEN.sub(lambda m: repr(m[0])[1:-1], text)


def hide(text):
    return SECRET.sub(lambda m: f"{m['name'] or ''}(hidden)", PRIVATE_KEY.sub("(hidden)", text))


def places(text):
    """(start, end) of each secret in the text."""
    blank = PRIVATE_KEY.sub(lambda m: "-" * (len(m[0]) - 1) + " ", text)  # the same length, so that the places stay true. The space ends the word
    return [m.span() for m in PRIVATE_KEY.finditer(text)] + [(m.end("name") if m["name"] else m.start(), m.end()) for m in SECRET.finditer(blank)]


def hide_command(text):
    """A command with each secret hidden, and all other characters as they are."""
    skipped = {i for m in SKIPPED.finditer(text) for i in range(*m.span())}
    at = [i for i in range(len(text)) if i not in skipped]  # where each character of the copy is in the text
    found = places(text) + [(at[a], at[b - 1] + 1) for a, b in places("".join(text[i] for i in at))]
    merged = []
    for a, b in sorted(found):
        if SKIPPED.match(text, a):  # a code taken as the value, as after "password:". The search in the copy finds the real value
            continue
        if merged and a < merged[-1][1]:
            merged[-1][1] = max(merged[-1][1], b)
        else:
            merged.append([a, b])
    parts, end = [], 0
    for a, b in merged:
        parts += [text[end:a], "(hidden)"]
        end = b
    return "".join(parts + [text[end:]])


def safe(text, lost=0, command=False):
    """What the window can show and the app can keep, and how many characters are cut. lost: cut before this call. The cut comes last: a half key would not look like a key."""
    if len(text) > 2 * READ:
        text = PRIVATE_KEY.sub("(hidden)", text)  # first: the cut here can take the first line of a key away
    gone = lost + max(0, len(text) - 2 * READ)
    if len(text) > 2 * READ:
        text = text[:READ] + text[-READ:]
    # A command: hide first. The letter of a code, as in \r, before a key would keep the key readable.
    text = (visible(hide_command(text)) if command else hide(clean(text))).strip("\n")
    if len(text) > FIRST + LAST:
        gone += len(text) - FIRST - LAST
        text = f"{text[:FIRST]}\n[… {gone} characters are cut here …]\n{text[-LAST:]}"
    return text, gone


def file_text(path):
    """(the output that a program put in a file, how many bytes are cut from its middle), or None."""
    try:
        with Path(path).open("rb") as f:
            size = f.seek(0, 2)
            f.seek(0)
            if size <= FILE:
                return f.read().decode(errors="replace"), 0
            start = f.read(FILE // 2)
            f.seek(size - FILE // 2)
            return (start + f.read()).decode(errors="replace"), size - FILE
    except OSError:
        return None


class Commands:
    """A command: {id, command, state, output, code, cut, at}. state: works, ok, failed, refused or stopped. output: None when the program did not give it."""

    def __init__(self, folder):
        self.folder, self.now = Path(folder), {}  # now: chat -> {id: command}, what the programs that are open run

    def path(self, name):
        return self.folder / f"{name}.commands"

    def start(self, name, key, command):
        text, gone = safe(command, command=True)
        data = self.now.setdefault(name, {})[key] = {"id": key, "command": text, "state": "works", "output": None, "code": None, "cut": gone, "at": time.time()}
        return self.keep(name, data)

    def end(self, name, key, state, output=None, code=None, lost=0):
        """The command with its end, or None when nobody saw its start."""
        data = self.now.get(name, {}).pop(key, None)
        if not data:
            return None
        text, gone = (None, 0) if output is None else safe(output, lost)
        return self.keep(name, {**data, "state": state, "output": text, "code": code, "cut": data["cut"] + gone})

    def close(self, name):
        """The program of the chat ended: the commands that still worked are stopped."""
        return [self.end(name, key, "stopped") for key in list(self.now.get(name, {}))]

    def keep(self, name, data):
        path = self.path(name)
        path.touch(mode=0o600)
        with path.open("a+b") as f:
            if f.seek(0, 2):
                f.seek(-1, 2)
                if f.read(1) != b"\n":  # half a line from a write that did not end
                    f.write(b"\n")
            f.write((json.dumps(data) + "\n").encode())
        if path.stat().st_size > FILE:
            path.write_text("".join(json.dumps(x) + "\n" for x in self.list(name)))
        return data

    def list(self, name):
        """The newest commands, in their order. The last line of a command counts."""
        try:
            lines = self.path(name).read_text().splitlines()
        except OSError:
            return []
        found = {}
        for line in lines:
            try:
                x = json.loads(line)
            except ValueError:  # half a line: the app or the disk stopped during its write
                continue
            found[x["id"]] = x
        works = self.now.get(name, {})
        return [{**x, "state": "stopped"} if x["state"] == "works" and x["id"] not in works else x for x in list(found.values())[-SHOWN:]]  # the app ended before the command

    def remove(self, name):
        self.now.pop(name, None)
        self.path(name).unlink(missing_ok=True)
