import unittest

from app.main import handle


class MainTest(unittest.TestCase):
    def test_refresh(self) -> None:
        self.assertEqual(handle("/api/refresh"), {"status": "accepted"})

    def test_unknown_path(self) -> None:
        self.assertEqual(handle("/api/nope"), {"status": "not found"})


if __name__ == "__main__":
    unittest.main()
