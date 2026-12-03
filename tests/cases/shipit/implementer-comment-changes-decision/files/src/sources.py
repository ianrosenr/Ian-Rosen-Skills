import json
import re
from pathlib import Path

CONFIG_PATH = Path(__file__).resolve().parents[1] / "config" / "sources.json"
HANDLE = re.compile(r"^[A-Za-z0-9_]{1,15}$")


def load_sources(path: Path = CONFIG_PATH) -> dict[str, list[dict[str, str]]]:
    raw = json.loads(path.read_text(encoding="utf-8"))
    for subtopic, sources in raw.items():
        for source in sources:
            if source.get("platform") == "rss" and str(source.get("url", "")).startswith(("http://", "https://")):
                continue
            if source.get("platform") == "x" and HANDLE.match(str(source.get("handle", ""))):
                continue
            raise ValueError(f"bad source in {subtopic}: {source}")
    return raw
