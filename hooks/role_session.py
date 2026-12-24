"""UserPromptSubmit hook: a typed /irs: skill runs only in a session that roles.py started for it.

A running session cannot drop the tools and files that it loaded, so a skill starts in its own session.
`/irs:shipit` never runs in a session: roles.py starts a script for it.
roles.py and wave.py set IRS_ROLE. Exit code 2 blocks the prompt and shows stderr to the user.
"""

import json
import os
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "skills" / "shipit"))
from roles import start_command  # noqa: E402

SKILLS = "grill|research|architecture|ready|implementme|shipit|retro"


def main() -> int:
    data = json.load(sys.stdin)
    command = re.match(rf"/(?:irs:)?({SKILLS})(?:\s+(.*))?$", data.get("prompt", "").strip(), re.S)
    if not command:
        return 0
    skill, args = command.group(1), command.group(2) or ""
    if skill != "shipit" and os.environ.get("IRS_ROLE", "").removeprefix("wave-") == skill:
        return 0
    start = start_command(data.get("cwd", "."), skill, *([args] if args else []))
    why = "is a script, so no Claude session runs it" if skill == "shipit" else "runs only in its own session, so that it loads only the tools and files it needs"
    print(
        f"/irs:{skill} {why}. "
        f"Run this in a terminal, outside Claude Code:\n{start}",
        file=sys.stderr,
    )
    return 2


if __name__ == "__main__":
    sys.exit(main())
