"""Makes the first message of an agent. It holds each text that the agent needs whole, so its first call reads no file again."""

from contracts import ROOT, RULES


def block(name, text):
    return f"<{name}>\n{text.strip()}\n</{name}>"


def project_rules(folder):
    """AGENTS.md of a repo. A repo with none: its CLAUDE.md and README.md."""
    names = ["AGENTS.md"] if (folder / "AGENTS.md").exists() else ["CLAUDE.md", "README.md"]
    return [block(name, (folder / name).read_text()) for name in names if (folder / name).exists()]


def message(*parts, **paths):
    """The blocks, then one line for each path or value."""
    return "\n\n".join([*parts, "\n".join(f"{name.replace('_', ' ')}: {value}" for name, value in paths.items())]) + "\n"


def page_paths(spec):
    """The page rules of an implementer: the full pass for the page item, else the update."""
    full = "architecture page" in spec.split("\n", 1)[0].lower()
    return {"page_text": RULES / f"page-{'instructions' if full else 'update'}.md", "page_templates": ROOT / "skills" / "architecture" / "page" / "templates"}
