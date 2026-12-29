"""Free tests of skills/shipit/usage_stop.py. Run: uv run --with pytest pytest tests/test_usage_stop.py"""
import sys
from datetime import datetime
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "skills" / "shipit"))
from usage_stop import again, text  # noqa: E402

FIRST, SECOND = datetime(2026, 12, 28, 22, 40).timestamp(), datetime(2027, 1, 3, 16, 0).timestamp()


@pytest.mark.parametrize("before", ["", "impl-1 gave no result: ", "the security review did not run: "])
@pytest.mark.parametrize("ends", [{"Claude": FIRST}, {"Claude": SECOND, "Codex": FIRST}, {"A New One": FIRST}])
def test_the_work_starts_again_when_the_first_limit_ends(before, ends):
    assert again(f"{before}{text(ends)} No other provider can run now") == FIRST + 120


@pytest.mark.parametrize("said", ["", "a test fails", f"The page says: {text({'Claude': FIRST})}", "Claude reached its usage limit"])
def test_other_texts_are_no_usage_limit(said):
    assert again(said) == 0
