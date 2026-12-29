"""The container that serves the page (container/). No Docker -> the app serves the page itself, so the owner can always open it."""

import hashlib
import os
import shutil
import subprocess
import urllib.request
from pathlib import Path

# The page in the container, and the app on the Mac (container/). Only the test container sets other values (tests/try_home.py).
URL, PORT = os.environ.get("IRS_HOME_PAGE", "http://127.0.0.1:4747"), int(os.environ.get("IRS_HOME_PORT", 4749))
COMPOSE = Path(__file__).resolve().parent / "container" / "compose.yaml"


def open_docker():
    """Start Docker Desktop in the background: on this Mac it does not start at the login by itself."""
    if shutil.which("docker") and subprocess.run(["docker", "info"], stdin=subprocess.DEVNULL, capture_output=True).returncode:
        subprocess.run(["open", "-g", "-a", "Docker"], capture_output=True)


def stop():
    if shutil.which("docker"):
        subprocess.run(["docker", "compose", "-f", str(COMPOSE), "down"], stdin=subprocess.DEVNULL, capture_output=True)


def version():
    """A name made from the files of the image. Docker makes a new image at each build, and then replaces the container, which cuts the page off.
    With this name it builds only when a file changed."""
    folder = COMPOSE.parents[1]
    files = sorted(p for part in ("container", "web") for p in (folder / part).rglob("*") if p.is_file())
    return hashlib.sha256(b"".join(str(p.relative_to(folder)).encode() + b"\0" + p.read_bytes() for p in files)).hexdigest()[:12]


def start():
    """Start the image of this version, and build it when it is not there. Return "" when the page runs, else the reason."""
    if not shutil.which("docker"):
        return "Docker is not installed"
    try:
        r = subprocess.run(["docker", "compose", "-f", str(COMPOSE), "up", "-d", "--wait"], env={**os.environ, "PAGE_VERSION": version()}, stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=120)
        if r.returncode:
            return (r.stderr.strip().splitlines() or ["docker compose failed"])[-1]
        with urllib.request.urlopen(f"{URL}/healthz", timeout=5):
            return ""
    except (OSError, subprocess.TimeoutExpired) as e:
        return str(e)
