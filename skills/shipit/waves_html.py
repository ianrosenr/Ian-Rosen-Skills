"""Draw the planned waves of plan.md as one HTML page, so the owner can check the plan by eye.

Run it from the app repo's main folder: python3 waves_html.py [--plan plan.md] [--out docs/waves.html] [--notes FILE]
It shows the order of the `after:` marks. A real run starts each item at once after the merges that it needs. It cannot see held items:
wave.py finds those only after each IMPLEMENTME.md exists. Items of draft chunks show too, marked "not ready".
--notes: a text file with plain-words notes for the owner (lines; "## " = heading, "- " = list item).
"""

import argparse
import html
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from plan_md import AFTER, ITEM, parse_plan  # noqa: E402

CHUNK_NAME = re.compile(r"^### Chunk (\d+): (.*?) \| status:")
FOLDERS = re.compile(r"\(folders: ([^)]*)\)")


def item_facts(text):
    """Per item id: chunk number, chunk name, short name, explicit after: mark, folders, fake data."""
    facts, chunk = {}, None
    for line in text.splitlines():
        if m := CHUNK_NAME.match(line):
            chunk = (int(m.group(1)), m.group(2))
        elif line.startswith("#"):
            chunk = None
        elif (m := ITEM.match(line)) and chunk:
            rest = m.group(3)
            folders = FOLDERS.search(rest)
            facts[m.group(2)] = {
                "chunk": chunk[0],
                "chunk_name": chunk[1],
                "name": rest.split(":", 1)[0].strip(),
                "explicit": bool(AFTER.search(rest)),
                "folders": {f.strip() for f in folders.group(1).split(",") if f.strip()} if folders else set(),
                "fake": "fake" in rest.lower(),
            }
    return facts


def plan_waves(chunks):
    """Return (waves, blocked). Each wave = item ids that can start once every earlier wave is merged."""
    items = {i["id"]: i for c in chunks for i in c["items"]}
    done = {t for t, i in items.items() if i["done"]}
    left = [t for t, i in items.items() if not i["done"]]
    waves = []
    while left:
        now = [t for t in left if all(d in done for d in items[t]["deps"])]
        if not now:
            break
        waves.append(now)
        done |= set(now)
        left = [t for t in left if t not in now]
    return waves, left


def warnings(chunks, facts, waves, blocked):
    items = {i["id"]: i for c in chunks for i in c["items"]}
    out = []
    for t, i in items.items():
        if i["done"] or t not in facts:
            continue
        f = facts[t]
        if not f["explicit"] and i["deps"] and facts.get(i["deps"][0], {}).get("chunk") != f["chunk"]:
            out.append(f"{t} has no after: mark, so it waits for {i['deps'][0]}, the last task of the chunk above. "
                       f"Add (after: ...) if it does not need that task.")
        unknown = [d for d in i["deps"] if d not in items]
        if unknown:
            out.append(f"{t} names {', '.join(unknown)}, which is not in plan.md. It never starts.")
    if blocked and not any("not in plan.md" in w for w in out):
        out.append(f"{', '.join(blocked)} never start: their after: marks make a loop.")
    for n, wave in enumerate(waves, 1):
        seen = {}
        for t in wave:
            for folder in facts.get(t, {}).get("folders", ()):
                if folder in seen:
                    out.append(f"Wave {n}: {seen[folder]} and {t} both change {folder}. "
                               f"If they change the same file, shipit holds {t} until the other PR is merged.")
                else:
                    seen[folder] = t
    return out


def notes_html(text):
    out, in_list = [], False
    for line in text.splitlines():
        line = line.strip()
        if line.startswith("- "):
            if not in_list:
                out.append("<ul>")
                in_list = True
            out.append(f"<li>{html.escape(line[2:])}</li>")
            continue
        if in_list:
            out.append("</ul>")
            in_list = False
        if line.startswith("## "):
            out.append(f"<h3>{html.escape(line[3:])}</h3>")
        elif line:
            out.append(f"<p>{html.escape(line)}</p>")
    if in_list:
        out.append("</ul>")
    return "\n".join(out)


STYLE = """
:root{color-scheme:light dark;--bg:light-dark(#fff,#0b0b0b);--ink:light-dark(#111,#f2f2f2);--soft:light-dark(#5b5b5b,#a8a8a8);
--line:light-dark(#d9d9d9,#333);--chip:light-dark(#f4f4f4,#181818);--field:light-dark(#b8f5d0,#0f2a1c);--warn:light-dark(#fff1c2,#3a2f0b)}
*{box-sizing:border-box;min-width:0}
body{background:var(--bg);color:var(--ink);font:16px/1.55 system-ui,sans-serif;margin:0;overflow-x:clip}
.band{padding:32px max(5vw,16px)}.wrap{max-width:1240px;margin:0 auto}
.hero{background:var(--field)}h1{font-size:clamp(28px,4vw,44px);line-height:1.1;margin:0 0 10px}
h2{font-size:24px;margin:0 0 10px}h3{font-size:18px;margin:16px 0 6px}p,li{max-width:75ch}
.scroll{overflow-x:auto}
.grid{display:grid;gap:8px;margin-top:12px}
.hd{font-weight:700;padding:6px 4px;border-bottom:2px solid var(--ink)}
.lane{font-weight:600;font-size:14px;padding:8px 4px;border-top:1px solid var(--line)}
.lane small{display:block;font-weight:400;color:var(--soft)}
.cell{border-top:1px solid var(--line);padding:6px 0;display:flex;flex-direction:column;gap:6px}
.t{background:var(--chip);border:1.5px solid var(--ink);border-radius:8px;padding:6px 9px;font-size:13px;line-height:1.35}
.t i{display:block;font-style:normal;color:var(--soft)}
.t.fake{border-style:dashed}.t.draft{opacity:.55}.t.owner{border-color:var(--soft);border-width:3px}
.t.implicit{box-shadow:inset 4px 0 0 #e0a800}
.warn{background:var(--warn);padding:10px 14px;border-radius:8px;margin:6px 0}
.key{display:flex;flex-wrap:wrap;gap:8px;margin-top:12px}
"""


def render(text, notes=""):
    chunks = parse_plan(text)
    facts = item_facts(text)
    waves, blocked = plan_waves(chunks)
    status = {c["n"]: c["status"] for c in chunks}
    items = {i["id"]: i for c in chunks for i in c["items"]}
    cols = [f"Wave {n}" for n in range(1, len(waves) + 1)] + (["Never starts"] if blocked else [])
    columns = waves + ([blocked] if blocked else [])
    lanes = sorted({facts[t]["chunk"] for col in columns for t in col if t in facts})
    names = {f["chunk"]: f["chunk_name"] for f in facts.values()}
    e = html.escape

    def chip(t):
        i, f = items[t], facts.get(t, {})
        cls = ["t"]
        if f.get("fake"):
            cls.append("fake")
        if status.get(f.get("chunk")) != "ready":
            cls.append("draft")
        if i["owner"]:
            cls.append("owner")
        if not f.get("explicit"):
            cls.append("implicit")
        after = ", ".join(i["deps"]) or "none"
        extra = " | owner task" if i["owner"] else ""
        extra += f" | repo: {i['repo']}" if i["repo"] else ""
        return (f'<div class="{" ".join(cls)}"><b>{e(t)}</b> {e(f.get("name", ""))}'
                f'<i>after: {e(after)}{"" if f.get("explicit") else " (no mark)"}{e(extra)}</i></div>')

    grid = [f'<div class="hd"></div>'] + [f'<div class="hd">{e(c)}</div>' for c in cols]
    for n in lanes:
        grid.append(f'<div class="lane">Chunk {n}<small>{e(names[n])} · {e(status.get(n, ""))}</small></div>')
        for col in columns:
            grid.append('<div class="cell">' + "".join(chip(t) for t in col if facts.get(t, {}).get("chunk") == n) + "</div>")
    warn = warnings(chunks, facts, waves, blocked)
    total = sum(len(w) for w in waves)
    summary = (f"{total} open tasks in {len(waves)} waves. The widest wave builds {max(map(len, waves), default=0)} tasks at once."
               if waves else "No open tasks.")
    width = f"grid-template-columns:150px repeat({len(cols)},minmax(170px,1fr));min-width:{150 + 180 * len(cols)}px"
    return f"""<!doctype html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>Planned waves</title><style>{STYLE}</style></head><body>
<div class="band hero"><div class="wrap"><h1>Planned waves</h1><p>{e(summary)}</p>
<p>Each column is one <code>/irs:shipit</code> run. It assumes that you merge every PR of a wave before the next run.
shipit also holds a task for one wave when it changes the same file as another task; this page cannot see that yet.</p></div></div>
<div class="band"><div class="wrap"><h2>Waves</h2><div class="scroll"><div class="grid" style="{width}">{"".join(grid)}</div></div>
<div class="key"><span class="t">Task</span><span class="t fake">Uses fake data</span><span class="t draft">Chunk not ready yet</span>
<span class="t owner">Owner task</span><span class="t implicit">No after: mark</span></div></div></div>
{"<div class='band'><div class='wrap'><h2>Check these</h2>" + "".join(f"<div class='warn'>{e(w)}</div>" for w in warn) + "</div></div>" if warn else ""}
{"<div class='band'><div class='wrap'><h2>Notes</h2>" + notes_html(notes) + "</div></div>" if notes.strip() else ""}
</body></html>
"""


def main():
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--plan", default="plan.md")
    p.add_argument("--out", default="docs/waves.html")
    p.add_argument("--notes")
    a = p.parse_args()
    notes = Path(a.notes).read_text() if a.notes else ""
    out = Path(a.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(render(Path(a.plan).read_text(), notes))
    print(out)


if __name__ == "__main__":
    main()
