"""Starts what the owner types: a skill in its own Claude session, the script shipit, or the app home.

    python3 roles.py <skill> [args]      (for example: python3 roles.py grill chunk 3)
`shipit` is not a session: `python3 roles.py shipit [args]` starts the script ship.py. `python3 roles.py home` starts home/home.py.
rules/contracts.json has the tools of each skill. contracts.py makes the options of `claude` from it.
"""

import os
import shlex
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

import plan_hand
from contracts import MODES, ROOT, claude_args, rules_text, session_env
from shell import Stop

PLUGINS = Path.home() / ".claude" / "plugins"
CLONE = PLUGINS / "marketplaces" / "irskills" / "skills" / "shipit" / "roles.py"  # a fixed path: the folder of the plugin has the version in its name


def start_command(folder, skill, *args):
    """What the owner types to start a skill in a folder. The short commands `shipit` and `irs` (docs/shipit.md) are used when this Mac has them."""
    name = "shipit" if skill == "shipit" else "irs"
    path = shutil.which(name)
    if path and b"irskills" in Path(path).read_bytes():  # not another program with this name
        words = [name] if skill == "shipit" else [name, skill]
    else:
        words = ["python3", str(CLONE if CLONE.exists() else Path(__file__).resolve()), skill]
    return f"cd {shlex.quote(str(folder))} && {shlex.join([*words, *args])}"


def update_plugin(cwd=None):
    """Install the newest skills, then return their folder, or None. Claude Code updates only after a session loaded its skills.

    A project has its own installed version, so update both scopes. No network -> keep the installed version.
    """
    for args in (["marketplace", "update", "irskills"], ["update", "irs@irskills", "--scope", "user"], ["update", "irs@irskills", "--scope", "project"]):
        try:
            subprocess.run(["claude", "plugin", *args], cwd=cwd, stdin=subprocess.DEVNULL, capture_output=True, timeout=30)
        except (OSError, subprocess.TimeoutExpired):
            return None
    r = subprocess.run(["git", "-C", str(PLUGINS / "marketplaces" / "irskills"), "rev-parse", "HEAD"], capture_output=True, text=True)
    folder = PLUGINS / "cache" / "irskills" / "irs" / r.stdout.strip()[:12]
    return folder if r.stdout.strip() and (folder / "skills" / "shipit" / "ship.py").exists() else None


def main():
    typed = [*dict.fromkeys(c["role"] for c in MODES.values() if c["start"] == "typed"), "shipit"]
    if len(sys.argv) < 2 or sys.argv[1] not in typed:
        sys.exit(f"usage: roles.py <{'|'.join(typed)}> [args]")
    role = sys.argv[1]
    newest = None
    if not os.environ.pop("IRS_NEWEST", None):  # set: the older version started this one
        print("Updating the irs skills...", flush=True)
        newest = update_plugin()
    if role in ("shipit", "home"):
        script = (newest or ROOT) / ("skills/shipit/ship.py" if role == "shipit" else "home/home.py")
        os.execv(sys.executable, [sys.executable, str(script), *sys.argv[2:]])
    here = newest / "skills" / "shipit" / "roles.py" if newest else None
    if here and here != Path(__file__).resolve():  # the rules and the contract come from the newest version too
        os.execve(sys.executable, [sys.executable, str(here), *sys.argv[1:]], {**os.environ, "IRS_NEWEST": "1"})
    start_typed(role, sys.argv[2:])


def start_typed(role, words):
    """Replace this process by the Claude session of a skill. The prompt comes first: --mcp-config and --tools take all the words that follow them."""
    mode, prompt, rules = next(m for m, c in MODES.items() if c["role"] == role and c["start"] == "typed"), " ".join([f"/irs:{role}", *words]), None
    if MODES[mode]["rules"] != "skill":
        given, added, prompt = f"skills: {ROOT / 'skills'}\n", (), " ".join([f"Start {role}.", *words])
        if role == "implementme":
            try:
                mode, given, added, prompt = plan_hand.prepare(Path.cwd(), words)
            except Stop as e:
                sys.exit(str(e))
        folder = Path(tempfile.mkdtemp(prefix="irs-"))  # it stays: Claude Code reads the file at the start of the session
        rules = folder / f"{mode}.md"
        rules.write_text(f"{rules_text(mode, added)}\n# Input\n{given}")
    os.execvpe("claude", ["claude", prompt, *claude_args(mode, rules)], session_env(mode))


if __name__ == "__main__":
    main()
