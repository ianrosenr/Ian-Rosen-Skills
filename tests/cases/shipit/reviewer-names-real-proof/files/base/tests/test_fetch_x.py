import sqlite3
import unittest
from unittest import mock

import fetch


def make_db() -> sqlite3.Connection:
    db = sqlite3.connect(":memory:")
    db.executescript(
        "CREATE TABLE items (source TEXT, post INTEGER);"
        "CREATE TABLE sources (name TEXT, cursor INTEGER);"
        "CREATE TABLE fetch_log (source TEXT, result TEXT);"
        "INSERT INTO sources VALUES ('ann', 100);"
    )
    return db


def cursor_of(db: sqlite3.Connection) -> int:
    return db.execute("SELECT cursor FROM sources").fetchone()[0]


class FetchXTest(unittest.TestCase):
    def test_failed_save_keeps_cursor(self) -> None:
        db = make_db()
        with mock.patch("fetch.save_items", side_effect=RuntimeError), self.assertRaises(RuntimeError):
            fetch.fetch_x(db, "ann", [101])
        self.assertEqual(cursor_of(db), 100)

    def test_save_moves_cursor(self) -> None:
        db = make_db()
        fetch.fetch_x(db, "ann", [101, 102])
        self.assertEqual(cursor_of(db), 102)

    def test_failed_save_is_atomic(self) -> None:
        db = make_db()
        db.execute(
            "CREATE TRIGGER boom BEFORE INSERT ON fetch_log BEGIN SELECT RAISE(ABORT, 'boom'); END"
        )
        with self.assertRaises(sqlite3.DatabaseError):
            fetch.fetch_x(db, "ann", [101])
        self.assertEqual(db.execute("SELECT count(*) FROM items").fetchone()[0], 0)
        self.assertEqual(cursor_of(db), 100)
        self.assertEqual(db.execute("SELECT count(*) FROM fetch_log").fetchone()[0], 0)
