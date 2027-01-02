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
    pr: int
    queued: list[str]

class Chats:
    all: dict[str, Chat]
    def list(self) -> list[About]: ...
    def __init__(self, folder: Path, changed: object, models: object, args: object = ..., env: object = ..., lead_env: object = ..., key: object = ..., chosen: object = ..., compacts: object = ...) -> None: ...
    def add(self, chat: str, title: str, cwd: Path, mode: str = ..., given: str = ..., provider: str | None = ..., repo: str = ..., item: str = ..., added: object = ...) -> str: ...
    def update(self, chat: str, *, step: Step | None) -> None: ...
    def send(self, chat: str, text: str, role: str = ..., context: str = ..., images: object = ..., entry: str | None = ..., now: object = ..., only_now: bool = ..., **more: object) -> str: ...
    def remove(self, chat: str, wipe: bool = ...) -> None: ...
    def entry(self, chat: str, role: str, text: str, images: object = ..., **more: object) -> str: ...
