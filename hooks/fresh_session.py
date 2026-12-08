"""UserPromptSubmit hook: block /irs:shipit in a session that has earlier work.

Claude Code gives the hook input as JSON on stdin. Exit code 2 blocks the
prompt and shows stderr to the user. A session is fresh when its transcript
has no assistant message: /clear starts a new, empty transcript file.
"""

import json
import re
import sys

MESSAGE = (
    "/irs:shipit runs only in a fresh session. Run /clear, then type the command again. "
    "Each model call reads the whole conversation again, so a fresh session costs less."
)


def is_main_reply(line: str) -> bool:
    if '"assistant"' not in line:
        return False
    try:
        entry = json.loads(line)
    except json.JSONDecodeError:
        return False
    return entry.get("type") == "assistant" and not entry.get("isSidechain")


def main() -> int:
    data = json.load(sys.stdin)
    if not re.match(r"/(irs:)?shipit\b", data.get("prompt", "").lstrip()):
        return 0
    try:
        with open(data.get("transcript_path", ""), encoding="utf-8") as transcript:
            used = any(is_main_reply(line) for line in transcript)
    except OSError:
        return 0  # no transcript file yet: a new session
    if used:
        print(MESSAGE, file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
