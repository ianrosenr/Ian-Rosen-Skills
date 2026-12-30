"""The address of the page, and the version of its files. The app serves the page itself (server.py)."""

import hashlib
import os
from pathlib import Path

# Only tests set other values. The test container serves the page at another address than its app (tests/try_home.py).
PORT = int(os.environ.get("IRS_HOME_PORT", 4747))
URL = os.environ.get("IRS_HOME_PAGE", f"http://127.0.0.1:{PORT}")
WEB = Path(__file__).resolve().parent / "web"


def version():
    """A name made from the files of the page. An open page loads again when it changes."""
    files = sorted(p for p in WEB.rglob("*") if p.is_file())
    return hashlib.sha256(b"".join(str(p.relative_to(WEB)).encode() + b"\0" + p.read_bytes() for p in files)).hexdigest()[:12]
