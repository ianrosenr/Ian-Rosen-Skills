#!/usr/bin/env python3
"""The shipit map: one page that shows each file of shipit and the order in which a run uses them. Rules: README.md in this folder.

    shipit_map.py todo             what this branch must change in the map, and nothing else to read
    shipit_map.py check            the same, and it ends with 1 when something is missing. `--ci`: for the job `proof` on GitHub
    shipit_map.py build <out.html> make the page. An error in one entry never stops it: the page shows the error
    shipit_map.py show <path>      what the page knows about one file

The code gives the facts (imports, functions, tools, limits). An entry has only what code cannot say. So a change of a fact needs no edit here.
"""
import ast
import json
import re
import subprocess
import sys
import tomllib
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
MAP = "docs/shipit-map"
# The groups of the page, in order: (id, title, paths). A file is in the first group that fits. `home/` is a layer on top: the page lists it, with no entry.
GROUPS = [
    ("engine", "The engine: Python scripts of shipit", ["skills/shipit/*.py"]),
    ("testing", "The record of the checks", ["skills/shipit/testing/*.py"]),
    ("hooks", "Hooks: they guard each agent", ["hooks/*.py", "hooks/hooks.json"]),
    ("contracts", "Contracts: model, tools and limits of each agent", ["rules/*.json", "rules/*.py"]),
    ("modes", "Rules of each agent", ["rules/modes/*.md"]),
    ("added", "Rules that a script adds when a fact is true", ["rules/added/*.md"]),
    ("files", "Files that an agent opens only when it needs them", ["rules/files/*.md"]),
    ("parts", "Parts: rules that two or more agents share", ["rules/parts/*.md"]),
    ("templates", "Skill file and templates of shipit", ["skills/shipit/*.md"]),
    ("skills", "The other skills: they make the plan that shipit builds", ["skills/*/*.md", "skills/*/*.py", "skills/architecture/page/**/*"]),
]
ENTRY_KEYS = {"job": str, "when": str, "detail": list, "reads": list, "writes": list}
STEP_KEYS = {"id": str, "title": str, "uses": list, "text": str, "item": str, "agent": str, "makes": list, "example": str}
OK = re.compile(r"(?m)^Map-ok: (\S+) (\S.{9,})$")  # in a commit message: the path, and why its entry stays right


def git(*args, check=True):
    p = subprocess.run(["git", "-C", str(ROOT), *args], capture_output=True, text=True)
    if check and p.returncode:
        sys.exit(f"git {' '.join(args)}: {p.stderr.strip()}")
    return p.stdout.strip()


def sources():
    """{path: group id} of each file that has an entry."""
    out = {}
    for group, _, globs in GROUPS:
        for g in globs:
            for p in sorted(ROOT.glob(g)):
                if p.is_file() and "__pycache__" not in p.parts:
                    out.setdefault(p.relative_to(ROOT).as_posix(), group)
    return out


def is_source(path):
    """True for a path that has an entry, also when the file is not there any more."""
    return any(re.fullmatch(re.escape(g).replace(r"\*\*/\*", ".+").replace(r"\*", "[^/]+"), path) for _, _, globs in GROUPS for g in globs)


def entry_path(path):
    return f"{MAP}/files/{path}.toml"


def load(path, keys=None):
    """(the data, the problems) of one TOML file."""
    try:
        data = tomllib.loads((ROOT / path).read_text())
    except FileNotFoundError:
        return {}, [f"{path}: this file is missing"]
    except tomllib.TOMLDecodeError as e:
        return {}, [f"{path}: {e}"]
    return data, wrong_keys(path, data, keys, ("job", "when")) if keys else []


def wrong_keys(where, data, keys, needed):
    out = [f"{where}: unknown key `{k}`" for k in data if k not in keys]
    out += [f"{where}: `{k}` must be a {keys[k].__name__}" for k in data if k in keys and not isinstance(data[k], keys[k])]
    return out + [f"{where}: `{k}` is missing" for k in needed if not data.get(k)]


def tree(text):
    try:
        return ast.parse(text)
    except SyntaxError:
        return ast.Module([], [])


def functions(text):
    """{name: its node} of each function, class and constant. A method is `Class.method`."""
    out = {}

    def walk(nodes, prefix=""):
        for n in nodes:
            if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                out[prefix + n.name] = n
                walk(n.body, prefix + n.name + ".")
            elif isinstance(n, ast.Assign) and not prefix:
                out.update({t.id: n for t in n.targets if isinstance(t, ast.Name)})
    walk(tree(text).body)
    return out


def changed_functions(old, new):
    """The names that are new, gone or different. A comment or a space is no change."""
    a, b = ({k: ast.dump(v) for k, v in functions(t).items()} for t in (old, new))
    return sorted(k for k in a.keys() | b.keys() if a.get(k) != b.get(k))


def same(path, old, new):
    """True when the page needs no look: only comments changed, or only values of contracts.json that the page reads itself."""
    if not (old and new):
        return False
    if path == "rules/contracts.json":
        a, b = ({k for mode in json.loads(t)["modes"].values() for k in mode} for t in (old, new))
        return a == b
    return path.endswith(".py") and ast.dump(tree(old)) == ast.dump(tree(new))


def runs():
    """([each run with its parts and steps], problems). Each step knows its file and line, so `todo` can point at it."""
    out, problems = [], []
    for folder in sorted((HERE / "runs").glob("*/")):
        base = f"{MAP}/runs/{folder.name}"
        run, wrong = load(f"{base}/run.toml")
        problems += wrong
        parts = []
        for name in run.get("parts", []):
            path = f"{base}/{name}.toml"
            part, wrong = load(path)
            problems += [f"{base}/run.toml: {x}" for x in wrong]
            text = (ROOT / path).read_text() if (ROOT / path).exists() else ""
            for s in part.get("step", []):
                problems += wrong_keys(f"{path} step {s.get('id')}", s, STEP_KEYS, ("id", "title", "uses", "text"))
                s["at"] = f"{path}:{text[:max(text.find(chr(34) + str(s.get('id')) + chr(34)), 0)].count(chr(10)) + 1}"
            parts.append({"id": name, "file": path, "title": part.get("title", name), "intro": part.get("intro", ""), "steps": part.get("step", [])})
        problems += [f"{base}/{p.name}: run.toml does not name this part" for p in folder.glob("*.toml") if p.stem not in [*run.get("parts", []), "run"]]
        ids = [s.get("id") for p in parts for s in p["steps"]]
        problems += [f"{base}: two steps have the id `{i}`" for i in sorted({str(i) for i in ids if ids.count(i) > 1})]
        out.append({**run, "id": folder.name, "parts": parts})
    return sorted(out, key=lambda r: r.get("order", 99)), problems


def steps(all_runs):
    return [s for r in all_runs for p in r["parts"] for s in p["steps"]]


def bad_uses(all_runs, known):
    """[(source path, step, text)] of each `uses` that names a file or a function that does not exist."""
    out, names = [], {}
    for s in steps(all_runs):
        for use in s.get("uses", []):
            path, _, name = use.partition("::")
            if path not in known:
                out.append((path, s, f"{s['at']}: `{use}`: there is no such file"))
            elif name:
                if path not in names:
                    names[path] = functions((ROOT / path).read_text())
                if name not in names[path]:
                    out.append((path, s, f"{s['at']}: `{use}`: there is no such function"))
    return out


def base_commit(ci):
    if ci:
        return git("rev-parse", "HEAD^1")  # HEAD is the merge of the PR into its base
    base = next((b for b in ("origin/main", "main") if git("rev-parse", "--verify", "-q", b, check=False)), None)
    return git("merge-base", base, "HEAD") if base else sys.exit("found no main branch to compare with")


def look(ci=False):
    """(one report for each changed source, the other problems). A problem of a file that this branch did not change is not reported."""
    base = base_commit(ci)
    changed = set(git("diff", "--no-renames", "--name-only", base).splitlines()) | set(git("ls-files", "--others", "--exclude-standard").splitlines())
    said = {p for p, _ in OK.findall(git("log", "--format=%B", f"{base}..HEAD"))}
    known = sources()
    all_runs, run_problems = runs()
    uses = bad_uses(all_runs, known)
    reports = []
    for path in sorted(p for p in changed if is_source(p)):
        entry, here = entry_path(path), path in known
        old = git("show", f"{base}:{path}", check=False)
        new = (ROOT / path).read_text() if here else ""
        py = path.endswith(".py")
        names = changed_functions(old, new) if py else []
        problem = ""
        if not here:
            problem = f"The file is gone. Delete {entry}" if (ROOT / entry).exists() else ""
        elif not (ROOT / entry).exists():
            problem = f"The file has no entry. Write {entry}"
        elif entry not in changed and path not in said and not same(path, old, new):
            problem = f"Correct {entry}, or say why it stays right"
        mine = [s for s in steps(all_runs) if any(u.partition("::")[0] == path for u in s.get("uses", []))]
        near = [s for s in mine if any(u.partition("::")[2] in names for u in s["uses"] if u.startswith(path + "::"))]
        reports.append({"path": path, "base": base, "problem": problem, "functions": names, "steps": near if py else mine, "count": len(mine)})
    ours = sorted(p for p in changed if p.startswith(MAP + "/"))
    others = [x for x in run_problems if any(p in x for p in ours)]
    for p in ours:
        if p.startswith(f"{MAP}/files/") and (ROOT / p).exists():
            others += load(p, ENTRY_KEYS)[1]
            if p not in map(entry_path, known) and not any(p in r["problem"] for r in reports):
                others.append(f"{p}: shipit has no such file")
    others += [text for path, s, text in uses if path in changed or s["at"].rsplit(":", 1)[0] in changed]
    return reports, others


def tell(reports, others, ci):
    start = "::error title=shipit map::" if ci else "TO DO: "
    for r in reports:
        if not (r["problem"] or r["steps"]):
            continue
        print(f"\n{r['path']}" + (f"  changed: {', '.join(r['functions'][:12])}" if r["functions"] else ""))
        if r["problem"]:
            print(f"{start}{r['path']}: {r['problem']}")
        for s in r["steps"]:
            print(f"  look at this step: {s['at']}  {s['title']}")
        print(f"  the change: git diff {r['base'][:9]} -- {r['path']}")
    for x in others:
        print(start + x)
    bad = bool(others or [r for r in reports if r["problem"]])
    if bad:
        print("\nRead only the files above. An entry stays right -> put this line in a commit message: Map-ok: <path> <why>\nThe form of an entry and of a step: docs/shipit-map/README.md")
    else:
        print("The shipit map is complete." if reports else "No file of shipit changed: the map needs nothing.")
    return int(bad)


def facts(known):
    """{path: what the code says about it}."""
    modes = json.loads((ROOT / "rules/contracts.json").read_text())["modes"]
    stems = {Path(p).stem: p for p in known if p.startswith("skills/shipit/") and p.endswith(".py") and "/testing/" not in p}
    stems |= {Path(p).stem: p for p in known if "/testing/" in p}
    out = {}
    for path, group in known.items():
        text = (ROOT / path).read_text()
        f = {"group": group, "lines": text.count("\n"), "imports": [], "starts": [], "agents": [], "functions": [], "doc": ""}
        if path.endswith(".py"):
            t = tree(text)
            f["doc"] = (ast.get_docstring(t) or "").split("\n\n")[0]
            f["functions"] = [{"name": k, "line": n.lineno, "doc": (ast.get_docstring(n) or "").split("\n")[0]} for k, n in functions(text).items() if not isinstance(n, ast.Assign)]
            for n in ast.walk(t):
                if isinstance(n, ast.Import):
                    f["imports"] += [stems[a.name.split(".")[-1]] for a in n.names if a.name.split(".")[-1] in stems]
                elif isinstance(n, ast.ImportFrom):
                    f["imports"] += [stems[x] for x in [(n.module or "").split(".")[-1], *(a.name for a in n.names)] if x in stems and (x == (n.module or "").split(".")[-1] or n.module == "testing")]
                elif isinstance(n, ast.Constant) and isinstance(n.value, str):
                    if n.value.endswith(".py") and Path(n.value).stem in stems and " " not in n.value:
                        f["starts"].append(stems[Path(n.value).stem])
                    if "-" in n.value and n.value in modes and f"rules/modes/{n.value}.md" in known:
                        f["agents"].append(f"rules/modes/{n.value}.md")
        elif group in ("modes", "added", "files", "parts"):
            f["parts"] = [f"rules/parts/{x}.md" for x in re.findall(r"(?m)^\{\{([a-z0-9-]+)\}\}$", text)]
            f["parts"] += [f"skills/{x}/SKILL.md" for x in re.findall(r"(?m)^\{\{skill:([a-z0-9-]+)\}\}$", text)]
            if group == "modes" and Path(path).stem in modes:
                f["contract"] = modes[Path(path).stem]
                f["added"] = {f"rules/added/{k}.md": v for k, v in f["contract"].get("added", {}).items()}
        for k in ("imports", "starts", "agents"):
            f[k] = sorted(set(f[k]) - {path})
        out[path] = f
    for path, f in out.items():
        f["used_by"] = sorted(p for p, g in out.items() if path in [*g["imports"], *g["starts"], *g["agents"], *g.get("parts", []), *g.get("added", {})])
    return out


def page_data():
    """All that the page shows."""
    known = sources()
    files, errors = facts(known), []
    all_runs, wrong = runs()
    errors += wrong + [x for _, _, x in bad_uses(all_runs, known)]
    for path, f in files.items():
        f["entry"], wrong = load(entry_path(path), ENTRY_KEYS)
        errors += wrong
    log = git("log", "-60", "--no-merges", "--format=%x1e%h%x1f%cs%x1f%s", "--name-only", "--", *[g.split("*")[0] for _, _, globs in GROUPS for g in globs], check=False)
    changes = []
    for block in log.split("\x1e")[1:]:
        head, *names = block.strip().splitlines()
        commit, day, title = head.split("\x1f")
        changes.append({"commit": commit, "day": day, "title": title, "files": [n for n in names if n in known]})
    home = {}
    for p in sorted((ROOT / "home").glob("*.py")):
        names = {a.name for n in ast.walk(tree(p.read_text())) if isinstance(n, ast.Import) for a in n.names} | {n.module for n in ast.walk(tree(p.read_text())) if isinstance(n, ast.ImportFrom)}
        if used := sorted(f"skills/shipit/{n}.py" for n in names if f"skills/shipit/{n}.py" in known):
            home[f"home/{p.name}"] = {"doc": (ast.get_docstring(tree(p.read_text())) or "").split("\n")[0], "uses": used}
    return {"commit": git("rev-parse", "--short", "HEAD"), "day": git("log", "-1", "--format=%cI"), "repo": "https://github.com/ianrosenr/Ian-Rosen-Skills",
            "groups": [{"id": i, "title": t} for i, t, _ in GROUPS], "files": files, "runs": all_runs, "changes": changes, "home": home, "errors": errors}


def build(out):
    data = page_data()
    text = json.dumps(data, ensure_ascii=False).replace("<", "\\u003c").replace("\u2028", "\\u2028").replace("\u2029", "\\u2029")
    Path(out).write_text((HERE / "template.html").read_text().replace("/*MAP-DATA*/null", text, 1))
    for e in data["errors"]:
        print(f"WARNING: {e}")
    print(f"{out}: {len(data['files'])} files, {len(steps(data['runs']))} steps, {len(data['errors'])} errors")


def main(words):
    ci = "--ci" in words
    words = [w for w in words if w != "--ci"]
    if words in (["todo"], ["check"]):
        bad = tell(*look(ci), ci)
        return bad if words == ["check"] else 0
    if len(words) == 2 and words[0] == "build":
        return build(words[1])
    if len(words) == 2 and words[0] == "show":
        print(json.dumps(facts(sources()).get(words[1]), indent=1))
        return 0
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
