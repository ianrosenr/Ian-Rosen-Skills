"""The types of a planning session row, for home/question_sessions.py and its test helpers. mypy.ini checks them."""
from typing import Literal, TypedDict

Next = Literal["grill", "architecture", "ready"]


class Step(TypedDict):
    n: int
    name: str
    next: Next


class SessionRow(Step):
    repo: str
    title: str
    chat: str  # "" until the owner starts it


class RepoLook(TypedDict):
    name: str
    folder: str
    plan: bool
    running: bool
    started: str
    rows: list[dict[str, object]]
    cards: list[dict[str, object]]
    checked: list[dict[str, str]]
    held: dict[str, dict[str, str]]  # the work chats with a hold (held.py)
    only_look: bool


class Look(RepoLook):
    session: SessionRow | None
    stopped: bool
    hold: str


class SessionRequest(TypedDict):
    repo: str
    n: int
    next: Next


class RunRow(TypedDict):
    repo: str
    pr: str
    since: int


class AppState(TypedDict):
    repos: list[Look]
    runs: list[RunRow]
