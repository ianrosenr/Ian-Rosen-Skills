"""Free tests: how the texts of shipit look in a terminal (terminal.py, board.py). Run: uv run --with pytest --with pyte pytest tests/test_terminal.py"""
import os
import pty
import sys
from pathlib import Path

import pytest

SHIPIT = Path(__file__).resolve().parents[1] / "skills" / "shipit"
sys.path.insert(0, str(SHIPIT))
import board  # noqa: E402
import run_record  # noqa: E402
import wave_report  # noqa: E402
from terminal import Page, wrap  # noqa: E402

pyte = pytest.importorskip("pyte")


def screen(code, columns=56, rows=20):
    """The lines that the owner sees after this Python code ran in a terminal of this size."""
    pid, fd = pty.fork()
    if pid == 0:
        os.environ.pop("COLUMNS", None)
        os.environ.pop("LINES", None)
        os.execv(sys.executable, [sys.executable, "-c", f"import fcntl, struct, sys, termios\nfcntl.ioctl(1, termios.TIOCSWINSZ, struct.pack('HHHH', {rows}, {columns}, 0, 0))\nsys.path.insert(0, {str(SHIPIT)!r})\n{code}"])
    data = b""
    while True:
        try:
            part = os.read(fd, 65536)
        except OSError:
            break
        if not part:
            break
        data += part
    os.waitpid(pid, 0)
    s = pyte.Screen(columns, rows)
    pyte.ByteStream(s).feed(data)
    return "\n".join(x.rstrip() for x in s.display).rstrip()


def test_the_table_changes_in_place_and_uses_plain_words():
    text = screen("""
from board import Board
b = Board()
b.show("T-1", "started", "planning", "Feedback chat")
b.show("T-2", "runs", "impl-1", "A name that is much too long for the width of this small terminal")
b.show("T-1", "warning, its plan is not in the fixed form", "x", "Feedback chat")
b.show("T-3", "owner task", "do it", "Pay")
b.show("T-1", "runs", "impl-2", "Feedback chat")
b.show("T-2", "PR", "https://x | you review it: a; b", "A name that is much too long for the width of this small terminal")
b.note("A text that is longer than one line of this terminal, so it needs a break.")
b.show("T-1", "merged", "https://x | merged by shipit", "Feedback chat")
""")
    assert text.splitlines() == ["  A text that is longer than one line of this terminal,", "  so it needs a break.", "",
                                 "  → A name that is much too long for…   your review", "  ✓ Feedback chat                       merged"]


def test_the_table_is_never_higher_than_the_window():
    text = screen("from board import Board\nb = Board()\nfor k in range(3):\n    for n in range(12):\n        b.show(f'T-{n}', 'runs', f'review-{k + 1}', f'Item {n}')", rows=8)
    assert text.count("Item 11") == 1 and text.count("review 3") == 6 and "review 2" not in text


def test_each_state_has_a_stage():
    states = [*wave_report.NEXT, run_record.NOT_CLEAN, run_record.ANDON, run_record.FAILING, run_record.FAILED, run_record.PAUSED, run_record.STOPPED]
    assert all(len(board.stage(s, "x")[1]) <= 19 for s in states)
    assert board.stage("PR", "https://x")[1] == "checks" and board.stage("PR", "u | shipit would merge it without your review")[1] == "your review" == board.stage("PR, no CI", "u")[1]


def test_a_line_breaks_between_words_and_a_command_stays_whole():
    assert wrap("Do this now: `git worktree remove x`", 20, "- ", "  ") == ["- Do this now:", "  `git worktree remove x`"]
    page = Page(30, False)
    page.exact("short", "      ")
    page.exact("https://github.com/me/app/pull/1234", "      ")
    assert page.text() == "      short\n  https://github.com/me/app/pull/1234"
