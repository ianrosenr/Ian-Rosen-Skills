from pathlib import Path

class Repo:
    folder: Path
    name: str
    common: Path

def git(folder: Path, *args: str) -> str: ...
def has_plan(folder: Path) -> bool: ...
