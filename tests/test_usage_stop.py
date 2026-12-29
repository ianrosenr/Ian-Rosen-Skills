"""Free tests of skills/shipit/usage_stop.py. Run: uv run --with pytest pytest tests/test_usage_stop.py"""
import sys
from datetime import datetime
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "skills" / "shipit"))
from usage_stop import again  # noqa: E402

AT = datetime(2026, 12, 28, 20, 42).timestamp()


@pytest.mark.parametrize("text, day, hour, minute", [
    ("You've hit your 5-hour limit · resets 10:40pm (America/New_York)", 28, 22, 41),
    ("impl-1 gave no result: You've hit your 5-hour limit · resets 4pm (America/New_York). Repair the cause.", 29, 16, 1),
    ("You've hit your session limit · resets 12am", 29, 0, 1),
    ("You've hit your weekly limit · resets Jan 3, 4pm", 28, 21, 42),  # not a plain time: one hour later
    ("the security review did not run: You've hit your Opus limit", 28, 21, 42),
])
def test_the_time_after_a_usage_limit(text, day, hour, minute):
    assert datetime.fromtimestamp(again(text, AT)) == datetime(2026, 12, day, hour, minute)


@pytest.mark.parametrize("text", ["", "a test fails", "The page says: You've hit your 5-hour limit", "You've hit your individual spend limit"])
def test_other_texts_are_no_usage_limit(text):
    assert again(text, AT) == 0
