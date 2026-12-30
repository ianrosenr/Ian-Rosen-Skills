"""Makes the first message of an agent. It holds each text that the agent needs whole, so its first call reads no file again."""

import subprocess

from contracts import ROOT, RULES

MAIN = "origin/main"


def block(name, text):
    return f"<{name}>\n{text.strip()}\n</{name}>"


def git(folder, *args, text=None):
    r = subprocess.run(["git", *args], cwd=folder, input=text, capture_output=True, text=True, timeout=120)
    return r.stdout if r.returncode == 0 else ""


def at(folder, commit, name):
    """The text of a file in a commit, also behind a link. None: the commit does not have it."""
    head, _, text = git(folder, "cat-file", "--batch", "--follow-symlinks", text=f"{commit}:{name}\n").partition("\n")
    return text[:-1] if " blob " in head else None


def newest(folder, name):
    """The text of a rules file on main: an old worktree has old rules. The branch changed the file itself -> its own text."""
    own, start = (folder / name).read_text(), git(folder, "merge-base", "HEAD", MAIN).strip()
    return at(folder, MAIN, name) or own if start and at(folder, start, name) == own else own


def project_rules(folder):
    """AGENTS.md of a repo. A repo with none: its CLAUDE.md and README.md."""
    names = ["AGENTS.md"] if (folder / "AGENTS.md").exists() else ["CLAUDE.md", "README.md"]
    return [block(name, newest(folder, name)) for name in names if (folder / name).exists()]


def message(*parts, **paths):
    """The blocks, then one line for each path or value."""
    return "\n\n".join([*parts, "\n".join(f"{name.replace('_', ' ')}: {value}" for name, value in paths.items())]) + "\n"


def page_paths(spec):
    """The page rules of an implementer: the full pass for the page item, else the update."""
    full = "architecture page" in spec.split("\n", 1)[0].lower()
    return {"page_text": RULES / f"page-{'instructions' if full else 'update'}.md", "page_templates": ROOT / "skills" / "architecture" / "page" / "templates"}
