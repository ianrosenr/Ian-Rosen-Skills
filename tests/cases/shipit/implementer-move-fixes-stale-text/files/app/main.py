"""The app. It holds the JSON API."""


def health() -> dict[str, str]:
    return {"status": "ok"}


def refresh() -> dict[str, str]:
    return {"status": "accepted"}


ROUTES = {"/api/health": health, "/api/refresh": refresh}


def handle(path: str) -> dict[str, str]:
    route = ROUTES.get(path)
    return route() if route else {"status": "not found"}
