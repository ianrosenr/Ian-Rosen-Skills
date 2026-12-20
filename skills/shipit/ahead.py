"""What the owner can answer now, while /irs:shipit builds. Run it from the app repo's main folder: python3 ahead.py [--plan plan.md] [--chunk N]

It reads the plan.md of the folder, with the answers that are not committed. It uses no network and changes nothing.
For the first 2 draft chunks in build order (or only chunk N) it prints the next session, the listed questions and the command that starts the session.
Then it prints each owner task that can be done now.
Under "Problems" it prints each mark `(rests on T-x: <fact>)` or `(rests on D-x: <fact>)` that is not safe. /irs:ready blocks on those lines.
A mark says: the owner gave an answer that needs this fact, before T-x was built or while D-x was in force. The planning session of the marked item
checks the fact. A mark can name another repo: `(rests on <repo> D-x: <fact>)`. Only the planning session checks that one.
"""

import argparse
import re
import shlex
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from wave import parse_plan  # noqa: E402

HEADER = re.compile(r"^### Chunk (\d+): (.*?) \| status: (\w+)")
RESTS = re.compile(r"\(rests on ([TD]-\d+): ")  # not a mark that names another repo
IN_FORCE = re.compile(r"^\|[^|]*\|([^|]*)\|", re.M)  # the Decision column of the In force table
SESSIONS = ("grill", "architecture")
# The marketplace clone has a fixed path. The plugin's own folder has the version in its name (hooks/role_session.py).
CLONE = Path.home() / ".claude" / "plugins" / "marketplaces" / "irskills" / "skills" / "shipit" / "roles.py"


def draft_chunks(text):
    """Each draft chunk: number, name, the next session (grill, architecture or ready) and the number of open questions."""
    chunks, current = [], None
    for line in text.splitlines():
        if m := HEADER.match(line):
            current = {"n": int(m.group(1)), "name": m.group(2), "status": m.group(3), "open": [], "questions": 0}
            chunks.append(current)
        elif line.startswith("#"):
            current = None
        elif current:
            current["open"] += [s for s in SESSIONS if line.lower().startswith(f"- [ ] {s} session")]
            current["questions"] += bool(re.match(r"- E-\d+", line)) and "(answered" not in line
    # /irs:ready blocks on a question that is left, so such a chunk goes back to architecture.
    return [{**c, "next": (c["open"] or (["architecture"] if c["questions"] else ["ready"]))[0]} for c in chunks if c["status"] == "draft"]


def owner_tasks(text):
    """The open owner tasks of ready chunks whose `after:` items are all done."""
    chunks = parse_plan(text)
    done = {i["id"] for c in chunks for i in c["items"] if i["done"]}
    return [i["line"].removeprefix("- [ ] ").split(" | ")[0] for c in chunks if c["status"] == "ready" for i in c["items"] if i["owner"] and not i["done"] and done.issuperset(i["deps"])]


def problems(text, chunk=None):
    """One line for each `rests on` mark that the planning session cannot check at the correct time."""
    out, chunks = [], parse_plan(text)
    items = {i["id"]: i for c in chunks for i in c["items"]}
    in_force = set(re.findall(r"D-\d+", " ".join(IN_FORCE.findall(text.split("### In force", 1)[-1].split("\n## ", 1)[0]))))
    for c in chunks:
        for i in c["items"] if chunk in (None, c["n"]) else []:
            for needed in [] if i["done"] else RESTS.findall(i["line"]):
                if needed[0] == "D":
                    if needed not in in_force:
                        out.append(f"{i['id']} rests on {needed}, which is not in force any more. Ask the question again.")
                elif needed not in items:
                    out.append(f"{i['id']} rests on {needed}, which is not in plan.md. Ask the question again.")
                elif items[needed]["done"]:
                    out.append(f"{i['id']} rests on {needed}, and {needed} is merged. Check the fact in the code, then remove the mark.")
                elif needed not in i["deps"]:
                    out.append(f"{i['id']} rests on {needed}, but its after: mark does not name {needed}. It can build before {needed} exists.")
    return out


def report(text, folder, roles, chunk=None):
    drafts = [c for c in draft_chunks(text) if chunk in (None, c["n"])][: None if chunk else 2]
    lines = ["Answer now, while shipit builds:" if drafts else "No draft chunk: nothing to answer now."]
    for c in drafts:
        args = f"chunk {c['n']}"
        lines.append(f"- Chunk {c['n']} ({c['name']}): next is /irs:{c['next']}. Questions listed: {c['questions']} (a session finds more). "
                     f"Start: cd {shlex.quote(str(folder))} && python3 {shlex.quote(str(roles))} {c['next']} {shlex.quote(args)}")
    lines += [f"- Owner task: {t}" for t in owner_tasks(text)] if chunk is None else []
    found = problems(text, chunk)
    return "\n".join(lines + (["Problems:"] + [f"- {p}" for p in found] if found else []))


def main():
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--plan", default="plan.md")
    p.add_argument("--chunk", type=int)
    a = p.parse_args()
    roles = CLONE if CLONE.exists() else Path(__file__).resolve().with_name("roles.py")
    print(report(Path(a.plan).read_text(), Path(a.plan).resolve().parent, roles, a.chunk))


if __name__ == "__main__":
    main()
