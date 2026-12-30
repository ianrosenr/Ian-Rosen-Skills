from typing import TypedDict

class Chunk(TypedDict):
    n: int
    status: str

def parse_plan(text: str) -> list[Chunk]: ...
