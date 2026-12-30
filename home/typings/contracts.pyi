from typing import TypedDict

class Mode(TypedDict):
    role: str
    rules: str

MODES: dict[str, Mode]
