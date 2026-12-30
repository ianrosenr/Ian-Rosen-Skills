"""The parent of the program in one terminal of the window. It ends all of the terminal when the app closes it, or when the app is gone.

    pty_guard.py <lifeline> <report> <program> <argv0> [argument ...]      stdin, stdout and stderr: the pty

lifeline: a pipe that only the app can write. It is at its end when the app closes it, and also when the app dies by any cause.
report: a pipe to the app. It gets the pid of the program, and `ended` when the program ends.
"""

import os
import select
import signal
import sys

from pty_processes import end_all


def tell(report, line):
    try:
        os.write(report, line)
    except OSError:
        pass  # the app is gone


def start(program, argv, close):
    """Start the program as the first program of a new session, with the pty as its terminal."""
    pid = os.fork()
    if pid:
        return pid
    try:
        for fd in close:
            os.close(fd)
        for sign in (signal.SIGPIPE, signal.SIGXFSZ):  # Python ignores them, and the program would inherit that
            signal.signal(sign, signal.SIG_DFL)
        os.login_tty(0)
        os.execvp(program, argv)
    except OSError as e:
        os.write(2, f"{program} did not start: {e.strerror}\r\n".encode())
    finally:
        os._exit(127)


def watch(child):
    """A function that says if the program ended.

    It does not reap the program. So the system gives the pid to no other program while the guard runs, and end_all() ends only this terminal.
    """
    if not hasattr(select, "kqueue"):  # Linux
        return lambda: os.waitid(os.P_PID, child, os.WEXITED | os.WNOHANG | os.WNOWAIT) is not None
    queue = select.kqueue()  # macOS has os.waitid only from Python 3.13
    try:
        queue.control([select.kevent(child, select.KQ_FILTER_PROC, select.KQ_EV_ADD, select.KQ_NOTE_EXIT)], 0)
    except ProcessLookupError:
        return lambda: True
    return lambda: bool(queue.control(None, 1, 0))


def main(lifeline, report, program, *argv):
    child = start(program, list(argv), [lifeline, report])
    null = os.open(os.devnull, os.O_RDWR)  # only the program keeps the pty
    for fd in (0, 1, 2):
        os.dup2(null, fd)
    for sign in (signal.SIGHUP, signal.SIGINT, signal.SIGTERM):
        signal.signal(sign, signal.SIG_IGN)
    tell(report, f"{child}\n".encode())
    exited, ended = watch(child), False
    while not select.select([lifeline], [], [], 0.2)[0]:
        if not ended and exited():
            ended = True
            tell(report, b"ended\n")
    end_all(child)


if __name__ == "__main__":
    main(int(sys.argv[1]), int(sys.argv[2]), *sys.argv[3:])
