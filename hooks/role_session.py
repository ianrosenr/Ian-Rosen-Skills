"""UserPromptSubmit hook: a typed /irs: skill runs only in a session that roles.py started for it.

A running session cannot drop the tools and files that it loaded, so a skill starts in its own session.
`/irs:shipit` never runs in a session: roles.py starts a script for it.
roles.py and wave.py set IRS_ROLE. Exit code 2 blocks the prompt and shows stderr to the user.
"""

import json
import os
import re
import shlex
import sys
from pathlib import Path

SKILLS = "grill|research|architecture|ready|implementme|shipit|retro"
# The marketplace clone has a fixed path. The plugin's own folder has the version in its name.
CLONE = Path.home() / ".claude" / "plugins" / "marketplaces" / "irskills"


def main() -> int:
    data = json.load(sys.stdin)
    command = re.match(rf"/(?:irs:)?({SKILLS})(?:\s+(.*))?$", data.get("prompt", "").strip(), re.S)
    if not command:
        return 0
    skill, args = command.group(1), command.group(2) or ""
    if skill != "shipit" and os.environ.get("IRS_ROLE", "").removeprefix("wave-") == skill:
        return 0
    root = CLONE if (CLONE / "skills" / "shipit" / "roles.py").exists() else Path(__file__).resolve().parents[1]
    start = f"cd {shlex.quote(data.get('cwd', '.'))} && python3 {shlex.quote(str(root / 'skills' / 'shipit' / 'roles.py'))} {skill}"
    if args:
        start += f" {shlex.quote(args)}"
    why = "is a script, so no Claude session runs it" if skill == "shipit" else "runs only in its own session, so that it loads only the tools and files it needs"
    print(
        f"/irs:{skill} {why}. "
        f"Run this in a terminal, outside Claude Code:\n{start}",
        file=sys.stderr,
    )
    return 2


if __name__ == "__main__":
    sys.exit(main())
