"""The live table of a wave in the terminal: one row for each item, with its stage in plain words. It changes in place.

Not in a terminal (a file, a test): one line for each change, as in wave.log.
"""

import shutil
import sys
import threading
import time
from contextlib import suppress

from terminal import CYAN, DIM, GREEN, RED, YELLOW, Page, color, width
from wave_report import DONE, WAITS, kind

RUNS, DONE_, YOURS, WAIT, BAD = ("●", CYAN), ("✓", GREEN), ("→", YELLOW), ("·", DIM), ("!", RED)
FOR_OWNER = {"PR, conflict": "conflict", "needs you": "asks you", "andon": "asks you", "approve plan": "read plan"}
STOPPED = ("failed", "failing", "not clean", "stopped", "blocked", "no clone", "PR closed", "PR, CI failed")


def stage(state, detail):
    """(the sign and its color, the stage in plain words) of an item."""
    if state == "started":
        return RUNS, "planning" if detail == "planning" else "building"
    if state == "runs":
        name, _, number = detail.partition("-")
        return RUNS, {"impl": "building" if number == "1" else "fixing", "review": f"review {number}", "security": "security review"}.get(name, detail)
    if kind(state) in DONE:
        return DONE_, "merged"
    if state in WAITS:
        return WAIT, "waiting"
    if state in FOR_OWNER:
        return YOURS, FOR_OWNER[state]
    if state in STOPPED:
        return BAD, "stopped"
    if state.startswith("PR"):
        return (RUNS, "checks") if state == "PR" and "you review it" not in detail and "would merge" not in detail else (YOURS, "your review")
    return YOURS, state


class Board:
    def __init__(self):
        self.live, self.columns, self.colors = sys.stdout.isatty(), width(), color()
        self.rows, self.drawn, self.lock, self.ended = {}, [], threading.Lock(), threading.Event()  # rows: item -> [sign, stage, name, since]

    def start(self):
        if self.live:
            threading.Thread(target=self.tick, daemon=True).start()

    def tick(self):
        """The minutes change with no event, so the owner sees that the run is alive."""
        while not self.ended.wait(5):
            self.draw()

    def stop(self):
        self.ended.set()

    def show(self, tid, state, detail, name=""):
        """A change of an item. A text that is not a stage of an item prints above the table and stays."""
        if not self.live:
            with suppress(OSError):  # the owner closed the window: the run must still end well
                print(f"{time.strftime('%H:%M:%S')} {tid}: {state}: {detail}", flush=True)
        elif state.startswith("SECURITY") or tid in ("wave", "shipit"):
            self.note(f"{name or tid}: {state}: {detail}" if tid != "shipit" else detail)
        elif not state.startswith("warning") and state != "owner task":  # a warning is for the report. The start text has the owner tasks
            with self.lock:
                sign, text = stage(state, detail)
                old = self.rows.get(tid)
                self.rows[tid] = [sign, text, name or tid, old[3] if old and old[1] == text else time.monotonic()]
            self.draw()

    def note(self, text):
        if not self.live:
            with suppress(OSError):
                print(f"\n{text}", flush=True)
            return
        page = Page(self.columns, self.colors)
        page.add(text, "  ", YELLOW)
        page.gap()
        self.draw(page.lines)

    def table(self):
        page = Page(self.columns, self.colors)
        order = [RUNS, YOURS, BAD, WAIT, DONE_]
        for (sign, style), text, name, since in sorted(self.rows.values(), key=lambda row: order.index(row[0])):
            minutes = f"{int((time.monotonic() - since) // 60)}m" if sign == RUNS[0] else ""
            room = self.columns - 22  # 4 for the sign, 12 for the stage, 4 for the minutes
            name = name if len(name) <= room else f"{name[:room - 1].rstrip()}…"
            page.lines.append(f"  {page.paint(sign, style)} {name:<{room}}  {page.paint(f'{text:<11}', style)}{page.paint(f'{minutes:>4}', DIM)}")
        return page.lines[-max(1, shutil.get_terminal_size().lines - 2):]  # the cursor cannot go up past the top of the window

    def draw(self, above=()):
        with self.lock, suppress(OSError):
            lines = self.table()
            if lines == self.drawn and not above:
                return
            up = f"\033[{len(self.drawn)}A" if self.drawn else ""
            sys.stdout.write("\r" + up + "\033[J" + "".join(f"{line}\n" for line in [*above, *lines]))
            sys.stdout.flush()
            self.drawn = lines
