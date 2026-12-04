import json
from pathlib import Path

from fastapi import FastAPI

LINKS = json.loads((Path(__file__).resolve().parents[2] / "config" / "links.json").read_text())
app = FastAPI(docs_url="/api/docs")


@app.get("/api/v1/links")
def list_links() -> list[str]:
    return LINKS
