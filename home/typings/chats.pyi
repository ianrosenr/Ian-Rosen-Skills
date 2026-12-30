from pathlib import Path
from typing import NotRequired, TypedDict

from session_row import Step

LEAD: str

class Chat(TypedDict):
    id: str
    repo: str
    provider: str
    step: NotRequired[Step | None]

class About(TypedDict):
    id: str
    busy: bool
    asks: list[object]
    question: bool

class Chats:
    all: dict[str, Chat]
    def list(self) -> list[About]: ...
    def add(self, chat: str, title: str, cwd: Path, mode: str, *, repo: str) -> str: ...
    def update(self, chat: str, *, step: Step | None) -> None: ...
    def send(self, chat: str, text: str) -> None: ...
    def remove(self, chat: str) -> None: ...
    def entry(self, chat: str, role: str, text: str) -> None: ...
