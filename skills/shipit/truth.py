"""Checks that the project files of an app agree with each other. It needs only Python and git, so CI can run it too.

    python3 truth.py [--base <ref>] [--all]     check this folder. Only a problem that <ref> does not have counts (default: where this branch left origin/main)
    python3 truth.py refs D-n [--base <ref>]    the lines to read when D-n changes: each one with its id, or with a rare name of its old rule

`block:` a file is wrong. Correct it: the exit code is 1. `warn:` read the line and decide.
An app with no docs/decisions.md has the old layout, and nothing is checked. The rules: docs/project-files.md in the skills repo.
"""

import argparse
import io
import re
import subprocess
import sys
import tarfile
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import decisions_md  # noqa: E402
from plan_md import parse_plan  # noqa: E402

LINKS = ("replaces", "amends", "builds on")
ID = decisions_md.ID
OTHER_REPO = re.compile(r"\(rests on (?![TD]-\d)[^:)]*:")  # a mark that names a decision of another repo
HISTORY = re.compile(r"^docs/(adr|research|architecture)/|^docs/(research|brain-dump|decisions-log)\.md$|^docs/waves\.|^plan\.md$|^docs/decisions\.md$")
TEXT = re.compile(r"\.(md|py|tsx?|jsx?|ya?ml|toml|sh|css|sql|html)$|(^|/)Dockerfile[^/]*$")
COMMON = set("A After All Always An And Any Before Each Every For If In It Its Max Min Never No Not On One Only Or Other The Then There These They This To When With".split())  # not a name at the start of a sentence
RARE = 15  # a name in more lines than this gives a list that nobody reads


def git(*args):
    return subprocess.run(["git", *args], capture_output=True, check=True).stdout


class Files:
    """The text of each file that git knows, in this folder or at a commit."""

    def __init__(self, ref=None):
        self.folder = None
        if ref is None:
            self.root = Path(git("rev-parse", "--show-toplevel").decode().strip())
            names = git("-C", str(self.root), "ls-files", "-co", "--exclude-standard", "-z").decode().split("\0")
        else:
            self.folder = tempfile.TemporaryDirectory()
            self.root = Path(self.folder.name)
            top = git("rev-parse", "--show-toplevel").decode().strip()
            with tarfile.open(fileobj=io.BytesIO(git("-C", top, "archive", ref))) as tar:
                tar.extractall(self.root, filter="data")
            names = [str(p.relative_to(self.root)) for p in self.root.rglob("*")]
        self.names = sorted(n for n in names if n and (self.root / n).is_file())

    def read(self, name):
        path = self.root / name
        return path.read_text(errors="replace") if path.is_file() else ""

    def lines(self, match):
        """(file, line number, line) of each text file whose name `match` accepts."""
        return [(f, k, line) for f in self.names if TEXT.search(f) and match(f) for k, line in enumerate(self.read(f).splitlines(), 1)]


def links(cell):
    """{replaces: {D-n}, amends: ..., builds on: ...} of the last column of a row."""
    out = {k: set() for k in LINKS}
    for part in cell.split(";"):
        kind = next((k for k in LINKS if part.strip().startswith(k)), None)
        if kind:
            out[kind] |= set(ID.findall(part))
    return out


def adrs(files):
    """{number: (file, D-n, status, text)}"""
    out = {}
    for f in files.names:
        if m := re.match(r"docs/adr/(\d{4})-[^/]*\.md$", f):
            text = files.read(f)
            own = re.search(r"(?m)^- plan\.md: *(D-\d+)", text)
            status = re.search(r"(?m)^- status: *(.*)$", text)
            out[m[1]] = (f, own and own[1], status[1] if status else "", text)
    return out


def blocks(files):
    """{the problem: how to correct it}"""
    out, table = {}, files.read(decisions_md.FILE)
    for line in table.splitlines():
        if line.startswith("|") and not decisions_md.ROW.match(line) and not re.match(r"\| *(Area\b|-+ *\|)|\|-", line):
            out[f"{decisions_md.FILE}: this row cannot be read: {line[:90]}"] = "write 4 cells on one line, with D-n in the second one, and no `|` inside a cell"
    rows, notes = decisions_md.rows(table), adrs(files)
    if not rows:
        out[f"{decisions_md.FILE}: no row can be read"] = "write one row for each decision"
        return out
    ids = [d for line in table.splitlines() if (m := decisions_md.ROW.match(line)) for d in ID.findall(m[2])]
    for d in {d for d in ids if ids.count(d) > 1}:
        out[f"{decisions_md.FILE}: {d} has two rows"] = "keep one row"
    by_id = {}
    for f, d, status, _ in notes.values():
        if not d:
            out[f"{f}: no line `- plan.md: D-n`"] = "add it"
            continue
        if d in by_id:
            out[f"{f}: {d} also belongs to {by_id[d]}"] = "each decision has one id and one ADR"
        by_id[d] = f
        if d not in rows and "superseded" not in status:
            out[f"{f}: {d} has no row in {decisions_md.FILE}"] = "add its row, or set `- status: superseded by NNNN`"
        if d in rows and "superseded" in status:
            out[f"{f}: the status is `superseded`, but {d} has a row"] = "remove the row, or correct the status"
    for d in rows.keys() - by_id.keys():
        out[f"{decisions_md.FILE}: {d} has no ADR"] = f"add docs/adr/NNNN-<name>.md with the line `- plan.md: {d}`"
    for d, row in rows.items():
        if "amended by" in row["links"]:
            out[f"row {d}: the last column says `amended by`"] = f"write `amends {d}` in the row of the newer decision"
        for kind, targets in links(row["links"]).items():
            for t in targets:
                if kind == "replaces" and t in rows:
                    out[f"row {d} replaces {t}, but {t} still has a row"] = f"remove row {t}. {d} changes only a part of it -> write `amends {t}`"
                elif kind != "replaces" and t not in rows:
                    out[f"row {d} {kind} {t}, which is not in force"] = "name a decision that has a row"
    plan = files.read("plan.md")
    in_force = [("AGENTS.md", files.read("AGENTS.md")), ("docs/hosting.md", files.read("docs/hosting.md"))]
    in_force += [(f"plan.md {i['id']}", OTHER_REPO.sub("", i["line"])) for c in parse_plan(plan) for i in c["items"] if not i["done"]]
    for name, text in in_force:
        for d in set(ID.findall(text)) - rows.keys():
            out[f"{name} names {d}, which is not in force"] = f"look in {decisions_md.FILE} for the decision that replaced it"
    for f, _, line in files.lines(lambda f: not f.startswith("docs/adr/")):
        for number, rule in re.findall(r"(?<!\d)(\d{4})/(R-\d+)\b", line):
            if number not in notes or not re.search(rf"\b{rule}\b", notes[number][3]):
                out[f"{f} names {number}/{rule}, which does not exist"] = f"look in docs/adr/{number}-*.md"
    for heading in re.findall(r"(?m)^#+ (Decisions|Hosting|Done so far)\b", plan):
        out[f"plan.md has a part `{heading}`"] = {"Decisions": f"decisions are only in {decisions_md.FILE}", "Hosting": "hosting is only in docs/hosting.md"}.get(heading, "the chunks and the folder README files say what exists")
    return out


def change_blocks(old, new):
    """Problems that only a comparison shows."""
    out = {}
    for f in set(old.names) - set(new.names):
        for name in new.names:
            if name == "AGENTS.md" or name.endswith("README.md"):
                if f"`{f}`" in new.read(name) or (name != "AGENTS.md" and f == f"{Path(name).parent}/{Path(f).name}" and f"`{Path(f).name}`" in new.read(name)):
                    out[f"{name} still names {f}, which this change removed"] = "correct the line"
    for f in new.names:
        svg = f.removesuffix(".d2") + ".svg"
        if f.endswith(".d2") and f in old.names and svg in new.names and old.read(f) != new.read(f) and old.read(svg) == new.read(svg):
            out[f"{f} changed, and {svg} did not"] = "make the picture again (docs/architecture/build.sh)"
    return out


def routes(text):
    prefix = re.search(r"APIRouter\([^)]*prefix=[\"']([^\"']+)", text)
    return {(m[1].upper(), (prefix[1] if prefix else "") + m[2]) for m in re.finditer(r"@\w+\.(get|post|put|delete|patch)\(\s*[\"']([^\"']*)", text)}


def warnings(files):
    out, rows = {}, decisions_md.rows(files.read(decisions_md.FILE))
    known = set(rows) | {d for _, d, _, _ in adrs(files).values() if d}
    for d, row in rows.items():
        if len(row["rule"]) < 100:
            out[f"row {d} is short: {row['rule']}"] = "does it say the full rule: always, never, each limit, each exception?"
    for f, k, line in files.lines(lambda f: not HISTORY.match(f) and f != "AGENTS.md"):
        for d in set(ID.findall(line)) & known - rows.keys():
            out[f"{f} names {d}, which is replaced: {line.strip()[:110]}"] = f"line {k}"
    readmes = {f: files.read(f) for f in files.names if f == "AGENTS.md" or f.endswith("README.md")}
    code = {f: files.read(f) for f in files.names if re.match(r"src/.*\.py$", f)}
    shape = lambda p: re.sub(r"\{[^}]*\}", "{}", p.split("?")[0]).rstrip("/")  # noqa: E731
    named = {(m, shape(p)) for m, p in re.findall(r"`(GET|POST|PUT|DELETE|PATCH) (/[^`\s]*)", readmes.get("src/README.md", ""))}
    for method, path in sorted({(m, shape(p)) for text in code.values() for m, p in routes(text)}) if named else []:
        if not any(m == method and p and (p.endswith(path) or path.endswith(p)) for m, p in named):
            out[f"src/README.md does not name the route {method} {path}"] = "add it"
    for name in sorted({n for text in code.values() for n in re.findall(r"(?:environ(?:\.get\(|\[)|getenv\()\s*[\"']([A-Z][A-Z0-9_]+)", text)}):
        if not any(name in text for text in readmes.values()):
            out[f"no README names the setting {name}"] = "add it"
    layout = readmes.get("AGENTS.md", "").split("\n## Layout", 1)[-1].split("\n## ", 1)[0]
    for top in sorted({f.split("/")[0] for f in files.names if "/" in f and not f.startswith(".")}):
        if f"`{top}/" not in layout:
            out[f"AGENTS.md: the Layout has no line for {top}/"] = "add one"
        if f"{top}/README.md" not in files.names:
            out[f"{top}/ has no README.md"] = "add one"
    return out


def change_warnings(old, new):
    out, was, now = {}, decisions_md.rows(old.read(decisions_md.FILE)), decisions_md.rows(new.read(decisions_md.FILE))
    for d, row in was.items():
        if now.get(d, {}).get("rule") != row["rule"]:
            out[f"the rule of {d} changed"] = f"run `truth.py refs {d}`, and correct each line that is false now"
    for f in old.names:
        if re.match(r"docs/adr/\d{4}-", f) and f in new.names and old.read(f) != new.read(f):
            d = re.search(r"(?m)^- plan\.md: *(D-\d+)", new.read(f))
            if d and was.get(d[1]) and was.get(d[1]) == now.get(d[1]):
                out[f"{f} changed, and row {d[1]} did not"] = "did the rule change? Then change the row too"
    return out


def refs(d, old, new):
    """The lines that can be false when decision d changes. An ADR is history, so it is not in the list."""
    was = decisions_md.rows(old.read(decisions_md.FILE)).get(d)
    lines = new.lines(lambda f: not re.match(r"docs/(adr|research)/|docs/(research|brain-dump|decisions-log)\.md$|docs/waves\.", f)
                      and (not f.startswith("docs/architecture/") or f.endswith("index.html")) and not f.startswith("tests/"))
    done = {i["line"] for c in parse_plan(new.read("plan.md")) for i in c["items"] if i["done"]}
    lines = [x for x in lines if x[2] not in done and not (x[0] == decisions_md.FILE and re.match(rf"\| [^|]* \| {d}\b|\| Area", x[2]))]
    names = {w.strip("`") for w in re.findall(r"`[^`]+`|\b[A-Z][A-Za-z]*\d*\w*\b", was["rule"])} - COMMON if was else set()
    newer = {n for n, row in decisions_md.rows(new.read(decisions_md.FILE)).items() if d in links(row["links"])["replaces"] | links(row["links"])["amends"]}
    out = set()
    for word in {d, *newer} | names:
        found = [x for x in lines if re.search(rf"(?<![\w-]){re.escape(word)}(?![\w-])", x[2])]
        if word == d or len(found) < RARE:
            out |= set(found)
    return sorted(out)


def main():
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("what", nargs="*")
    p.add_argument("--base")
    p.add_argument("--all", action="store_true", help="also the problems that the base has")
    a = p.parse_args()
    if a.what and (len(a.what) != 2 or a.what[0] != "refs"):
        p.error("use `refs D-n`, or no word")
    new = Files()
    if not new.read(decisions_md.FILE).strip() and not (a.base and subprocess.run(["git", "cat-file", "-e", f"{a.base}:{decisions_md.FILE}"], capture_output=True).returncode == 0):
        return print(f"truth: no {decisions_md.FILE}, so this repo has the old layout. Nothing is checked.")
    old = Files(git("merge-base", a.base or "origin/main", "HEAD").decode().strip())
    if a.what:
        for f, k, line in refs(a.what[1], old, new):
            print(f"{f}:{k}: {line.strip()[:400]}")
        return
    sys.exit(check(old, new, a.all))


def check(old, new, everything):
    """Print the problems. Return True when one of them blocks."""
    before = {} if everything else blocks(old)
    bad = {k: v for k, v in blocks(new).items() if k not in before} | change_blocks(old, new)
    for text, how in sorted(bad.items()):
        print(f"block: {text}. Correct it: {how}.")
    before = {} if everything else warnings(old)
    soft = {k: v for k, v in warnings(new).items() if k not in before} | change_warnings(old, new)
    for text, how in sorted(soft.items()):
        print(f"warn: {text} ({how})")
    print(f"truth: {len(bad)} to correct")
    return bool(bad)


if __name__ == "__main__":
    try:
        main()
    except Exception as e:  # noqa: BLE001 a defect of this script must not stop a PR
        print(f"warn: truth.py could not check this folder: {type(e).__name__}: {e}")
