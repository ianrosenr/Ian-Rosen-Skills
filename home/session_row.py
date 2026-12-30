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
