"""Makes the complete text of each file in `modes/`, `added/` and `files/`, and writes it in `complete/`. Run: python3 rules/join.py

A line `{{name}}` becomes the text of `parts/name.md`. A part can hold other parts.
A line `{{skill:name}}` becomes the section `## Rules` of `skills/name/SKILL.md`, up to the end of that file.
The agents get the files of `complete/`. Never edit those by hand: tests/test_rules.py compares them with the sources.
"""

import re
from pathlib import Path

HERE = Path(__file__).resolve().parent
SOURCES = ("modes", "added", "files")
MARK = re.compile(r"(?m)^\{\{([a-z0-9-]+)\}\}$")
SKILL = re.compile(r"(?m)^\{\{skill:([a-z0-9-]+)\}\}$")


def joined(text):
    while MARK.search(text):
        text = MARK.sub(lambda m: (HERE / "parts" / f"{m[1]}.md").read_text().strip(), text)
    text = SKILL.sub(lambda m: (HERE.parent / "skills" / m[1] / "SKILL.md").read_text().split("\n## Rules\n", 1)[1].strip(), text)
    return text.strip() + "\n"


def complete():
    """{file name: its complete text}."""
    return {p.name: joined(p.read_text()) for folder in SOURCES for p in sorted((HERE / folder).glob("*.md"))}


def main():
    out = HERE / "complete"
    out.mkdir(exist_ok=True)
    texts = complete()
    for old in out.glob("*.md"):
        if old.name not in texts:
            old.unlink()
    for name, text in texts.items():
        (out / name).write_text(text)
    print(f"{len(texts)} files written")


if __name__ == "__main__":
    main()
