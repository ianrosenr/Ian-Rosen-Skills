import sqlite3

DB = "/data/links.db"  # /data is a PVC (PersistentVolumeClaim) volume


def list_links() -> list[str]:
    with sqlite3.connect(DB) as db:
        return [row[0] for row in db.execute("SELECT url FROM links ORDER BY id")]
