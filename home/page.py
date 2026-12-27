"""The container that serves the page (container/). No Docker -> the app serves the page itself, so the owner can always open it."""

import shutil
import subprocess
import urllib.request
from pathlib import Path

URL, PORT = "http://127.0.0.1:4747", 4749  # the page in the container, and the app on the Mac (container/nginx.conf)
COMPOSE = Path(__file__).resolve().parent / "container" / "compose.yaml"


def start():
    """Build the image of this version and start it. Return "" when the page runs, else the reason."""
    if not shutil.which("docker"):
        return "Docker is not installed"
    try:
        r = subprocess.run(["docker", "compose", "-f", str(COMPOSE), "up", "-d", "--build", "--wait"], stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=120)
        if r.returncode:
            return (r.stderr.strip().splitlines() or ["docker compose failed"])[-1]
        with urllib.request.urlopen(f"{URL}/healthz", timeout=5):
            return ""
    except (OSError, subprocess.TimeoutExpired) as e:
        return str(e)
