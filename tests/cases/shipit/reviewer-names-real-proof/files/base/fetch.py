"""Save the posts of one source."""
import sqlite3


def save_items(db: sqlite3.Connection, source: str, posts: list[int]) -> None:
    """Save the posts, the cursor and the ok row in one transaction."""
    with db:
        db.executemany("INSERT INTO items VALUES (?, ?)", [(source, post) for post in posts])
        db.execute("UPDATE sources SET cursor = ? WHERE name = ?", (max(posts), source))
        db.execute("INSERT INTO fetch_log VALUES (?, 'ok')", (source,))


def fetch_x(db: sqlite3.Connection, source: str, posts: list[int]) -> None:
    save_items(db, source, posts)
