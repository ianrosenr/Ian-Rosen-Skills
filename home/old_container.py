"""Frees the port of the app from the container of an earlier version: it served the page, and Docker starts it again by itself."""

import errno
import shutil
import socket
import subprocess
import time

NAME = "shipit-dash"
WAIT = 15  # seconds for the port to get free


def busy(port):
    """True when the server cannot listen on this port now."""
    with socket.socket() as s:
        s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)  # as the server does
        try:
            s.bind(("127.0.0.1", port))
        except OSError as e:
            return e.errno == errno.EADDRINUSE
    return False


def free_port(port):
    """Remove the old container, but only when the port is busy. A port that stays busy is for the caller."""
    if not busy(port) or not shutil.which("docker"):
        return
    try:
        subprocess.run(["docker", "rm", "-f", NAME], stdin=subprocess.DEVNULL, capture_output=True, timeout=30)
    except (OSError, subprocess.TimeoutExpired) as e:
        print(f"The old container {NAME} stays: {e}", flush=True)
        return
    end = time.monotonic() + WAIT
    while busy(port) and time.monotonic() < end:
        time.sleep(0.2)
