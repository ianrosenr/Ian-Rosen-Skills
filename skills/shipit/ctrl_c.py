"""Ctrl+C in a run of shipit: the first one lets the running agents finish, the second one stops them."""

import signal


def catch(first):
    """Call first() at the first Ctrl+C. The second one, a request to end (SIGTERM) or a closed window (SIGHUP) raises KeyboardInterrupt.
    It raises one time only: a third Ctrl+C must not break the end of the run."""
    pressed = []

    def end(*_):
        for sign in (signal.SIGINT, signal.SIGTERM, signal.SIGHUP):
            signal.signal(sign, signal.SIG_IGN)
        raise KeyboardInterrupt

    def interrupt(*_):
        if pressed:
            end()
        pressed.append(True)
        first()

    signal.signal(signal.SIGINT, interrupt)
    signal.signal(signal.SIGTERM, end)
    signal.signal(signal.SIGHUP, end)
