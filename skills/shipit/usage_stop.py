"""Reads from the last words of a session that the plan of the owner was at its usage limit, and when the work can start again."""

import re
import time
from datetime import datetime, timedelta

SAID = re.compile(r"(?:^|gave no result: |did not run: )You've hit your (?:[\w-]+ )?(?:session|weekly|usage|[\w-]+-hour|Opus|Sonnet) limit\b(?:\W+resets (\d{1,2}(?::\d\d)?[ap]m)\b)?")
NOT_KNOWN = 3600  # seconds until the next try when the text gives no plain time, for example for a weekly limit. A try at a full limit costs no tokens


def again(text, at):
    """The time when the work can start again, in seconds, or 0 when the text names no usage limit. at: when the session ended."""
    if not (m := SAID.search(text.strip())):
        return 0
    if not m[1]:
        return at + NOT_KNOWN
    hour = datetime.strptime(m[1], "%I:%M%p" if ":" in m[1] else "%I%p")
    end = datetime.fromtimestamp(at).replace(hour=hour.hour, minute=hour.minute, second=0, microsecond=0)
    if end.timestamp() < at:
        end += timedelta(days=1)
    return end.timestamp() + 60  # a little later: the limit then starts again for sure


def clock(when):
    return time.strftime("%H:%M", time.localtime(when))
