"""What the tests of the planning sessions do in the app, with the types of its rows. mypy.ini checks it."""
from pathlib import Path
from typing import Literal, Protocol

from session_row import Look, SessionRequest, SessionRow


class App(Protocol):
    state: list[Look]

    def look(self) -> None: ...
    def post(self, path: Literal["session"], data: SessionRequest) -> dict[str, str]: ...


class World(Protocol):
    app: Path


def plan(w: World, h: App, text: str) -> SessionRow | None:
    """Write the plan of the repo `app`. Return its session row, or None when it has none."""
    (w.app / "plan.md").write_text(text)
    h.look()
    return next(x for x in h.state if x["name"] == "app")["session"]


def click(h: App, row: SessionRow) -> str:
    """Press the check mark of the row. Return its chat."""
    return h.post("session", {"repo": row["repo"], "n": row["n"], "next": row["next"]})["chat"]


def required_plan(w: World, h: App, text: str) -> SessionRow:
    row = plan(w, h, text)
    assert row is not None
    return row
