"""Starts what the owner types: a skill in its own session of the chosen provider, the script shipit, or the app home.

    python3 roles.py <skill> [args]      (for example: python3 roles.py grill chunk 3)
`shipit` is not a session: `python3 roles.py shipit [args]` starts the script ship.py. `python3 roles.py home` starts home/home.py.
rules/contracts.json has the tools of each skill. The adapter of the provider (provider_<name>.py) makes the options of its program from it.
"""

import os
import shlex
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

if __name__ == "__main__" and sys.argv[1:] == ["home", "--service"]:  # an install of an older version starts the app this way. Before the imports: an error in one of them must not stop it
    os.execv(sys.executable, [sys.executable, str(Path(__file__).resolve().parents[2] / "home" / "boot.py")])

import plan_hand
import providers
from contracts import MODES, ROOT, rules_text, session_env
from shell import Stop

OWN = Path.home() / ".config" / "shipit" / "skills"  # a git clone of the skills repo, on a Mac where no program installs the skills (docs/providers.md)
INSTALLED = [OWN, *(a.SKILLS for n in providers.PROVIDERS if hasattr(a := providers.adapter(n), "SKILLS"))]  # then the clone that the program of a provider keeps
# for a program that has no commands of the plugin: the texts name `/irs:<skill>`, and the owner can type that only in a terminal, in another form
NO_PLUGIN = ("This program has no command that starts with `/irs:`. The owner starts each skill in a terminal. `/irs:<name> <args>` in this text is `irs <name> <args>` there, and `/irs:shipit <args>` is `shipit <args>`.\n"
             "Give the owner only the terminal form, with `cd <the folder>` when it is not this folder. `/clear` and `/exit` mean: the owner ends this session.\n")
CLONE = next((f for f in INSTALLED if f.exists()), INSTALLED[-1]) / "skills" / "shipit" / "roles.py"  # a fixed path, so a short command can name it


def start_command(folder, skill, *args):
    """What the owner types to start a skill in a folder. The short commands `shipit` and `irs` (docs/shipit.md) are used when this Mac has them."""
    name = "shipit" if skill == "shipit" else "irs"
    path = shutil.which(name)
    if path and b"skills/shipit/roles.py" in Path(path).read_bytes():  # not another program with this name
        words = [name] if skill == "shipit" else [name, skill]
    else:
        words = ["python3", str(CLONE if CLONE.exists() else Path(__file__).resolve()), skill]
    return f"cd {shlex.quote(str(folder))} && {shlex.join([*words, *args])}"


def pull(folder):
    """Get the newest commits of a git clone of the skills. Return the folder, or None when it did not work (no network, or changes of the owner)."""
    try:
        r = subprocess.run(["git", "-C", str(folder), "pull", "--ff-only", "--quiet"], cwd=folder, stdin=subprocess.DEVNULL, capture_output=True, timeout=30)
    except (OSError, subprocess.TimeoutExpired):
        return None
    return folder if r.returncode == 0 and (folder / "skills" / "shipit" / "ship.py").exists() else None


def update_plugin(cwd=None):
    """Install the newest skills, then return their folder, or None. No network -> keep the installed version.

    A provider whose program keeps its own copy of the skills updates that copy (`update_skills` in its adapter). Else git updates the installed clone.
    """
    adapter = providers.adapter()
    if hasattr(adapter, "update_skills"):
        return adapter.update_skills(cwd)
    return pull(CLONE.parents[2]) if CLONE.exists() else None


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


def skill_text(role):
    """The text of a skill for a program that loads no plugin: its SKILL.md with no header, and where its other files are."""
    folder = ROOT / "skills" / role
    text = (folder / "SKILL.md").read_text().split("\n---\n", 1)[-1]
    return f"{text}\n# Input\nThis skill's directory: {folder}\nThe words after `Start {role}.` are the args.\n"


def start_typed(role, words):
    """Replace this process by the session of a skill, in the program of the provider that providers.resolve() gives."""
    mode, rules = next(m for m, c in MODES.items() if c["role"] == role and c["start"] == "typed"), None
    prompt = " ".join([f"Start {role}.", *words])
    if MODES[mode]["rules"] != "skill":
        given, added = f"skills: {ROOT / 'skills'}\n", ()
        if role == "implementme":
            try:
                mode, given, added, prompt = plan_hand.prepare(Path.cwd(), words)
            except Stop as e:
                sys.exit(str(e))
        text = f"{rules_text(mode, added)}\n# Input\n{given}"
    provider, model, why = providers.resolve(mode)
    adapter = providers.adapter(provider)
    if problem := providers.missing(provider):
        sys.exit(f"{problem} Choose another one: shipit provider <{'|'.join([providers.AUTO, *providers.PROVIDERS])}>")
    if why:
        print(f"{role} starts in {providers.name(provider)}, because {why}.", flush=True)
    if MODES[mode]["rules"] == "skill" and getattr(adapter, "LOADS_SKILLS", False):  # the plugin of the program has the text of the skill
        text, prompt = None, " ".join([adapter.SKILL_PROMPT.format(role=role), *words])
    elif MODES[mode]["rules"] == "skill":
        text = skill_text(role)
    if text and not getattr(adapter, "LOADS_SKILLS", False):
        text += NO_PLUGIN
    if text:
        folder = Path(tempfile.mkdtemp(prefix="irs-"))  # it stays: the program reads the file at the start of the session
        rules = folder / f"{mode}.md"
        rules.write_text(text)
    command = adapter.typed(mode, model, prompt, rules)
    os.execvpe(command[0], command, session_env(mode, provider))


if __name__ == "__main__":
    main()
