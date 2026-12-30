"""Saves the record of each test run in one SQLite file for all repos of this Mac. It keeps numbers and names, never the output or a variable."""

import os
import sqlite3
from contextlib import closing, contextmanager
from pathlib import Path

FORMAT = 1
FIELDS = {"id": "TEXT PRIMARY KEY", "at": "REAL", "repo": "TEXT", "worktree": "TEXT", "branch": "TEXT", "folder": "TEXT", "command": "TEXT", "caller": "TEXT", "key": "TEXT",
          "changed": "INTEGER",  # 1: a file changed during the run
          "queued": "REAL", "seconds": "REAL", "cpu": "REAL",
          "memory_mb": "REAL",  # of the largest process of the run, not of all processes together
          "workers": "INTEGER", "exit": "INTEGER",  # exit is empty: the run did not come to its end
          "passed": "INTEGER", "failed": "INTEGER", "skipped": "INTEGER"}


class Newer(Exception):
    """A newer shipit made this file."""


def file():
    return Path(os.environ.get("IRS_TEST_HOME") or Path.home() / ".config" / "shipit" / "tests") / "runs.db"


@contextmanager
def open_db():
    file().parent.mkdir(parents=True, exist_ok=True)
    with closing(sqlite3.connect(file(), timeout=5)) as db, db:
        db.row_factory = sqlite3.Row
        found = db.execute("PRAGMA user_version").fetchone()[0]
        if found > FORMAT:
            raise Newer(f"{file()} has format {found}, and this shipit knows {FORMAT}")
        db.execute(f"CREATE TABLE IF NOT EXISTS runs ({', '.join(f'{k} {v}' for k, v in FIELDS.items())})")
        db.execute(f"PRAGMA user_version = {FORMAT}")
        yield db


def add(run):
    with open_db() as db:
        db.execute(f"INSERT INTO runs ({', '.join(run)}) VALUES ({', '.join('?' * len(run))})", list(run.values()))


def runs():
    with open_db() as db:
        return [dict(r) for r in db.execute("SELECT * FROM runs ORDER BY at, rowid")]
