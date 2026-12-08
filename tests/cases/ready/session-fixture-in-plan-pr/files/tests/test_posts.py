import json
import unittest
from pathlib import Path

from posts import parse_posts

FIXTURES = Path(__file__).parent / "fixtures"


class PostsTest(unittest.TestCase):
    def test_page1(self):
        answer = json.loads((FIXTURES / "page1.json").read_text())
        self.assertEqual(len(parse_posts(answer)), 5)
