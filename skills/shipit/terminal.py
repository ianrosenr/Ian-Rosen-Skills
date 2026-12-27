"""How text looks in the terminal of the owner: the width, the colors and the line breaks. No other file breaks a line or knows a color code."""

import os
import re
import shutil
import sys
import textwrap

BOLD, DIM, RED, GREEN, YELLOW, CYAN = "1", "2", "31", "32", "33", "36"
# A line break in a command breaks its copy, so these stay in one piece.
COMMAND = re.compile(r"`[^`]+`|git worktree remove --force \S+|git branch -D \S+|git push -u .*? --fill|gh repo clone \S+ [^\s;]+|/irs:\w+(?: T-\d+)?(?: plan=\S+)?")


def width():
    return max(40, min(90, shutil.get_terminal_size().columns))


def color():
    """IRS_COLOR: ship.py reads the output of this program and prints it in a terminal."""
    return "NO_COLOR" not in os.environ and (sys.stdout.isatty() or "IRS_COLOR" in os.environ)


def wrap(text, columns, first="", rest=""):
    text = COMMAND.sub(lambda m: m[0].replace(" ", "\0"), text)
    lines = textwrap.wrap(text, columns, initial_indent=first, subsequent_indent=rest, break_long_words=False, break_on_hyphens=False)
    return [line.replace("\0", " ") for line in lines]


def fit(text):
    """A text of some lines, with line breaks between words. Not in a terminal: no change."""
    if not sys.stdout.isatty():
        return text
    out = []
    for line in text.split("\n"):
        pad = re.match(r"\s*(?:- )?", line)[0]
        out += wrap(line.strip(), width(), re.match(r"\s*", line)[0], " " * len(pad)) or [""]
    return "\n".join(out)


class Page:
    """Collects the lines of one text for the owner."""

    def __init__(self, columns, colors):
        self.columns, self.colors, self.lines = columns, colors, []

    def paint(self, text, style):
        return f"\033[{style}m{text}\033[0m" if self.colors and style else text

    def gap(self):
        self.lines.append("")

    def add(self, text, first="", style=""):
        """One paragraph. first: the start of its first line. The other lines start below its text."""
        self.lines += [self.paint(line, style) for line in wrap(text, self.columns, first, " " * len(first))]

    def heading(self, text, style):
        self.lines += ["", self.paint(text, f"{BOLD};{style}")]

    def rule(self):
        self.lines.append(self.paint("─" * self.columns, DIM))

    def exact(self, text, pad):
        """A link or a command. It is never cut, so the owner can click or copy it. Too long for its place -> it starts near the edge."""
        for row in text.splitlines():
            self.lines.append(self.paint(f"{pad if len(pad) + len(row) <= self.columns else '  '}{row}", CYAN))

    def text(self):
        return "\n".join(self.lines)
