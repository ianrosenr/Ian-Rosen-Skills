"""The message of a session that stopped because each provider is at its usage limit, and when the work can start again. sessions.py writes the message, and the app reads it from the result of a run."""

import re
import time

FORM = "%Y-%m-%d %H:%M"
SAID = re.compile(r"(?:^|gave no result: |did not run: )[\w ]+ reached (?:its usage limit|their usage limits)\. The (?:first )?limit starts again at (\d{4}-\d\d-\d\d \d\d:\d\d)\.")


def text(ends):
    """ends: {the name of a full provider: when its limit starts again}. The first end counts, because then one provider can work again."""
    when = time.strftime(FORM, time.localtime(min(ends.values())))
    if len(ends) == 1:
        return f"{next(iter(ends))} reached its usage limit. The limit starts again at {when}."
    return f"{' and '.join(ends)} reached their usage limits. The first limit starts again at {when}."


def again(said):
    """The time when the work can start again, in seconds, or 0 when the text names no usage limit."""
    if not (m := SAID.search(said.strip())):
        return 0
    return time.mktime(time.strptime(m[1], FORM)) + 120  # the text has no seconds, and a little later the limit starts again for sure


def clock(when):
    """A time for the owner. A weekly limit can end on another day."""
    return time.strftime("%H:%M" if when - time.time() < 20 * 3600 else "%A %H:%M", time.localtime(when))
