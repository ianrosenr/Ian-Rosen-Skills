"""shipit home and a new version: a correction of a conflict does not delay the restart, and it goes on over it."""
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from test_conflicts import DONE, app, h, w  # noqa: E402,F401
from test_home import until  # noqa: E402

import restart  # noqa: E402


def test_a_correction_does_not_delay_the_restart_and_goes_on_after_it(h, w, monkeypatch):
    monkeypatch.delenv("COLUMNS", raising=False)
    go = w.tmp / "go"
    w.conflict("a.py", "LIMIT = 5\n", "LIMIT = 9\n")
    w.set("AGENT", f"while [ ! -f '{go}' ]; do sleep 0.05; done; echo 'LIMIT = 7' > a.py; {DONE % 'a.py'}")
    repo = h.repos["app"]
    repo.refresh()
    h.conflicts.refresh()
    h.look()
    h.conflicts.start(repo, 7)
    try:
        until(w.agents, 30)
        h.versions.pending = "new"
        assert restart.waits(h) == [] and restart.decide(h)

        again = app.Home(w.tmp / "home", w.app.parent)
        try:
            again.repos["app"] = repo
            again.conflicts.refresh()
            again.look()
            again.start_corrections()  # it starts no second agent
            assert again.conflicts.taken == {"app"}  # the new app knows that the correction works
        finally:
            again.chats.stop()
            again.server.server_close()
    finally:
        go.touch()
        end = time.time() + 30
        while h.conflicts.now and time.time() < end:
            time.sleep(0.02)
    assert w.agents() == 1 and w.show("a.py") == "LIMIT = 7"
