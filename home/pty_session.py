"""One terminal of the window: a program in a pty, its size, its input, and its newest output in memory."""

import bisect
import fcntl
import os
import pwd
import select
import struct
import subprocess
import sys
import termios
import threading
import time
from pathlib import Path

import pty_modes
from pty_processes import members

GUARD = Path(__file__).resolve().parent / "pty_guard.py"
KEPT = 1_000_000  # bytes of the newest output that a terminal keeps
PART = 128_000  # bytes of output in one event of the stream
WAIT = 10  # seconds that a program can take to read a part of the input


def login_shell():
    return pwd.getpwuid(os.getuid()).pw_shell or "/bin/zsh"


def environment():
    """Built new, so no key and no IRS_ value of the app is in it. The login shell adds the rest."""
    me = pwd.getpwuid(os.getuid())
    return {"TERM": "xterm-256color", "LANG": "en_US.UTF-8", "HOME": os.environ.get("HOME") or me.pw_dir, "USER": me.pw_name,
            "SHELL": login_shell(), "PATH": "/usr/bin:/bin:/usr/sbin:/sbin"}


def size_of(cols, rows):
    cols, rows = int(cols), int(rows)
    if not (2 <= cols <= 1000 and 1 <= rows <= 1000):
        raise ValueError("This size is not possible for a terminal")
    return cols, rows, struct.pack("HHHH", rows, cols, 0, 0)


class Session:
    """command: the program and its arguments, or None for the login shell. changed: the condition that wakes the streams."""

    def __init__(self, folder, command, cols, rows, changed, on_end):
        cols, rows, size = size_of(cols, rows)
        self.sizes = [(0, cols, rows)]  # (position, cols, rows): the output from this position on is for this size
        shell = login_shell()
        program, argv = (command[0], list(command)) if command else (shell, ["-" + Path(shell).name])  # "-": a login shell
        self.shell = None if command else Path(shell).name
        self.changed, self.on_end, self.ended = changed, on_end, False
        self.data, self.start, self.shown = bytearray(), 0, 0  # start: how much output is dropped. shown: how far a window got it
        self.modes = {}  # the terminal modes of the dropped output
        self.writing, self.closed = threading.Lock(), False
        self.master, slave = os.openpty()
        lifeline, self.lifeline = os.pipe()
        self.report, report = os.pipe()
        try:
            fcntl.ioctl(self.master, termios.TIOCSWINSZ, size)
            self.guard = subprocess.Popen([sys.executable, "-E", "-s", str(GUARD), str(lifeline), str(report), program, *argv], stdin=slave, stdout=slave, stderr=slave,
                                          pass_fds=[lifeline, report], cwd=folder, env=environment(), start_new_session=True)
        except BaseException:
            for fd in (self.master, self.lifeline, self.report):
                os.close(fd)
            raise
        finally:
            for fd in (slave, lifeline, report):
                os.close(fd)
        os.set_blocking(self.master, False)
        said = b""
        while b"\n" not in said:
            if not (part := os.read(self.report, 100)):
                break
            said += part
        first, _, rest = said.partition(b"\n")
        self.pid = int(first or 0)  # 0: the guard did not start the program
        self.ended = b"ended" in rest
        self.thread = threading.Thread(target=self.read, daemon=True)
        self.thread.start()

    def read(self):
        """Runs in a thread until the guard ends. The program never waits for a window: old output goes away."""
        open_ = [self.master, self.report]
        while self.report in open_:
            ready = select.select(open_, [], [])[0]
            if self.master in ready:
                try:
                    part = os.read(self.master, 65536)
                except BlockingIOError:
                    part = None
                except OSError:
                    part = b""
                if part:
                    self.keep(part)
                elif part is not None:
                    open_.remove(self.master)  # no program has the pty any more
            if self.report in ready:
                said = os.read(self.report, 100)
                if b"ended" in said or not said:
                    self.end()
                if not said:
                    open_.remove(self.report)

    def keep(self, part):
        with self.changed:
            self.data += part
            if (extra := len(self.data) - KEPT) > 0:
                line = self.data.find(b"\n", extra, extra + 4096)  # start at a new line, not in the middle of a color code
                cut = pty_modes.whole(self.data, extra if line < 0 else line + 1)
                pty_modes.note(self.modes, self.data[:cut])
                del self.data[:cut]
                self.start += cut
                while len(self.sizes) > 1 and self.sizes[1][0] <= self.start:
                    del self.sizes[0]
            self.changed.notify_all()

    def end(self):
        if not self.ended:
            self.ended = True
            self.on_end()

    def part(self, at):
        """The output after position `at`, or None. old: a window got it before, so the terminal of the page must not answer it again.
        at None: the window has nothing yet. It gets a part also when there is no output, so it learns the size."""
        first, at = at is None, at or 0
        end = self.start + len(self.data)
        reset = not self.start <= at <= end  # the window missed output that is not kept any more
        if reset:
            at = self.start
        if at == end and not reset and not first:
            return None
        old = at < self.shown
        here = bisect.bisect_right(self.sizes, (at, 1001)) - 1  # 1001: more than each number of columns
        _, cols, rows = self.sizes[here]
        after = self.sizes[here + 1][0] if here + 1 < len(self.sizes) else end  # one part has one size
        stop = min(after, at + PART, self.shown if old else end)
        self.shown = max(self.shown, stop)
        data = bytes(self.data[at - self.start:stop - self.start])
        if reset:  # the window starts from nothing
            data = pty_modes.again(self.modes) + data
        return {"at": stop, "end": end, "old": old, "reset": reset, "cols": cols, "rows": rows, "data": data}

    def write(self, data):
        """Input for the program. It waits when the program reads slowly, and gives up when it reads nothing."""
        with self.writing:
            view, until = memoryview(data), time.monotonic() + WAIT
            while view:
                if self.closed:
                    raise ValueError("This terminal is closed")
                if select.select([], [self.master], [], 0.1)[1]:
                    try:
                        view = view[os.write(self.master, view[:4096]):]
                        until = time.monotonic() + WAIT
                        continue
                    except BlockingIOError:
                        time.sleep(0.01)
                    except OSError as e:
                        raise ValueError("No program reads the input of this terminal") from e
                if time.monotonic() > until:
                    raise ValueError("The program does not read its input")

    def resize(self, cols, rows):
        cols, rows, size = size_of(cols, rows)
        with self.writing:
            if not self.closed:
                with self.changed:  # no output comes in between the position and the new size
                    if self.sizes[-1][1:] != (cols, rows):
                        at = self.start + len(self.data)
                        if self.sizes[-1][0] == at:  # no output had the last size
                            self.sizes.pop()
                        self.sizes.append((at, cols, rows))
                    fcntl.ioctl(self.master, termios.TIOCSWINSZ, size)  # the system then sends SIGWINCH to the program

    def busy(self, rows):
        """True when something runs besides the idle shell. rows: pty_processes.table()."""
        found = members(self.pid, rows) if self.pid else set()
        if self.ended:
            return bool(found - {self.pid})
        # A given command is busy while it runs. `exec less` keeps the pid of the shell, so the name counts too.
        return self.shell is None or found != {self.pid} or Path(rows[self.pid][2].lstrip("-")).name != self.shell

    def close(self):
        """End the program and all that it started. It waits for the end."""
        self.closed = True  # an input that waits gives up at once
        os.close(self.lifeline)
        self.thread.join(10)
        with self.writing:
            self.closed = True
            os.close(self.master)
        if not self.thread.is_alive():
            os.close(self.report)
        try:
            self.guard.wait(10)
        except subprocess.TimeoutExpired:
            self.guard.kill()
