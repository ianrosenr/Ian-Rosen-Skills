"""The main-thread time of each frame while a border of shipit home is dragged, in Chrome, with long made-up chats.

    uv run --with playwright python tests/measure_drag.py [folder of the code]

The folder is this repo when nothing is typed. To compare, give a checkout of another commit: the script and the data stay the same.
One frame is one move of the pointer. The press and the release of the button each have their own frame and column.
A frame's time is the sum of the tasks of the main thread of the page, from a Chrome trace: script, style, layout and paint.
A border that the code does not have shows as "no border".
"""
import json
import os
import statistics
import sys
import tempfile
import threading
from pathlib import Path

CODE = Path(sys.argv[1] if len(sys.argv) > 1 else Path(__file__).resolve().parents[1]).resolve()
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "skills" / "shipit"))
from browser import launch_chrome  # noqa: E402  (of this repo: an older checkout can have none)

sys.path.insert(0, str(CODE / "tests"))

import home_world  # noqa: E402  (also puts home/ of that code on the path)
from playwright.sync_api import sync_playwright  # noqa: E402

import home as app  # noqa: E402
import repos  # noqa: E402
import run_lock  # noqa: E402

MESSAGES, STEPS, STEP = 1000, 30, 5
# name of the border: the direction that makes its panel larger (x, y)
BORDERS = {
    "Width of the list": (1, 0),
    "Width of the open item": (-1, 0),
    "Height of the facts of the item": (0, 1),
    "Height of the commands of the lead agent": (0, -1),
    "Height of the commands of the item": (0, -1),
    "Height of Chats": (0, 1),
}
TEXT = "This sentence is long, so the text wraps in a different way at each width. " * 3


def made_up(folder):
    world = home_world.World(folder)
    os.environ.update(world.env)
    run_lock.lock_path = lambda repo: folder / "no.lock"
    repos.lock_path = lambda repo: folder / "wave.lock"
    (folder / "home").mkdir()
    home = app.Home(folder / "home", world.root)
    for r in home.repos.values():
        r.refresh()
    home.look()
    newest = home.chats.entries
    home.chats.entries = lambda chat, limit=2 * MESSAGES: newest(chat, limit)  # the window gets only the newest 400 by itself
    threading.Thread(target=home.server.serve_forever, daemon=True).start()
    item = home.post("talk", {"card": "app:T-1", "provider": "claude"})["chat"]
    for chat in ("lead", item):
        for i in range(MESSAGES):
            home.chats.entry(chat, "agent", f"**Part {i}.** {TEXT}\n\n- one `thing`\n- another thing")
        name = home.chats.path(chat).stem
        for i in range(30):
            home.chats.command(chat, home.chats.commands.start(name, f"c{i}", f"echo {i}"))
            home.chats.command(chat, home.chats.commands.end(name, f"c{i}", "ok", f"{i}\n" * 5, 0))
    return home


def frames(page, browser, border, way):
    """The times in ms of the frame of the press, of the frames of one drag, out and back, and of the frame of the release."""
    at = border.bounding_box()
    x, y = (at["x"] + at["width"] / 2, at["y"] + min(200, at["height"] / 2)) if way[0] else (at["x"] + 60, at["y"] + at["height"] / 2)
    mark = "n => new Promise(done => requestAnimationFrame(() => setTimeout(() => { performance.mark('frame-' + n); done(); })))"
    page.mouse.move(x, y)
    browser.start_tracing(page=page, categories=["toplevel", "blink.user_timing", "__metadata"])
    page.evaluate(mark, 0)
    page.mouse.down()  # the first frame: the button goes down
    page.evaluate(mark, 1)
    offsets = [*range(1, STEPS + 1), *range(STEPS - 1, -1, -1)]
    for n, k in enumerate(offsets, 2):
        page.mouse.move(x + way[0] * k * STEP, y + way[1] * k * STEP)
        page.evaluate(mark, n)
    page.mouse.up()
    page.evaluate(mark, len(offsets) + 2)  # the last frame: the button goes up
    events = json.loads(browser.stop_tracing())["traceEvents"]
    marks = sorted({e["name"]: e for e in events if e["name"].startswith("frame-")}.values(), key=lambda e: e["ts"])
    main = (marks[0]["pid"], marks[0]["tid"])
    tasks = [e for e in events if e["name"] in ("RunTask", "ThreadControllerImpl::RunTask") and e.get("ph") == "X" and (e["pid"], e["tid"]) == main]
    out = []
    for a, b in zip(marks, marks[1:]):
        inside = sorted((e["ts"], e["ts"] + e["dur"]) for e in tasks if a["ts"] <= e["ts"] < b["ts"])
        total, end = 0, 0
        for start, stop in inside:  # a task can be inside another one: count its time one time
            total += max(0, stop - max(start, end))
            end = max(end, stop)
        out.append(total / 1000)
    return out[0], out[1:-1], out[-1]


def main():
    with tempfile.TemporaryDirectory() as temp, sync_playwright() as p:
        home = made_up(Path(temp))
        browser = launch_chrome(p)
        page = browser.new_page(viewport={"width": 1400, "height": 800})
        page.goto(home.enter())
        page.locator("#rail button.row", has_text="Login page").first.click()
        for part in ("#lead", "#pane"):
            page.wait_for_function(f"() => document.querySelectorAll('{part} .msg').length >= {MESSAGES}", timeout=60000)
            page.locator(f"{part} .head button", has_text="Terminal").click()
            page.locator(f"{part} .term article").first.wait_for()
        for log in page.locator(".log").all():  # the owner reads in the middle of the chat
            log.evaluate("log => { log.scrollTop = log.scrollHeight / 2; }")
        print(f"Chrome {browser.version}, 1400x800, {MESSAGES} messages in each of 2 chats. Code: {CODE.name}")
        print(f"{'border':44}{'frames':>7}{'median ms':>11}{'max ms':>9}{'over 16 ms':>12}{'press ms':>10}{'release ms':>12}")
        for name, way in BORDERS.items():
            border = page.locator(f'[role=separator][aria-label="{name}"]')  # a role query is slow with this many messages
            if not border.count():
                print(f"{name:44}{'no border':>10}")
                continue
            press, times, release = frames(page, browser, border, way)
            times = [press, *times, release]
            print(f"{name:44}{len(times):>7}{statistics.median(times):>11.1f}{max(times):>9.1f}{sum(t > 16 for t in times):>12}{press:>10.1f}{release:>12.1f}")
        browser.close()
        home.chats.stop()
        home.server.shutdown()
        home.server.server_close()


if __name__ == "__main__":
    main()
