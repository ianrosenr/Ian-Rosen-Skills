"""Ctrl+C in a run of shipit: the first one lets the running agents finish, the second one stops them."""

import signal


def catch(first):
    """Call first() at the first Ctrl+C. The second one, or a request to end (SIGTERM), raises KeyboardInterrupt."""
    pressed = []

    def interrupt(*_):
        if pressed:
            raise KeyboardInterrupt
        pressed.append(True)
        first()

    def end(*_):
        raise KeyboardInterrupt

    signal.signal(signal.SIGINT, interrupt)
    signal.signal(signal.SIGTERM, end)
