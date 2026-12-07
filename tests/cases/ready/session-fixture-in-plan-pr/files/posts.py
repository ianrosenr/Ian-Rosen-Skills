"""Turn one timeline answer into posts."""


def parse_posts(answer: dict) -> list[dict]:
    """Return one dict per post: id and text. An answer with no `data` gives []."""
    return [{"id": p["id"], "text": p["text"]} for p in answer.get("data", [])]
