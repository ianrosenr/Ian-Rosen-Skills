import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from sources import load_sources  # noqa: E402


class SourcesTest(unittest.TestCase):
    def test_config_file_loads(self) -> None:
        self.assertIn("ai.engineering", load_sources())


if __name__ == "__main__":
    unittest.main()
