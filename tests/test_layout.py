"""The borders that the owner drags in shipit home (home/web/layout.js), in a real browser. Run: uv run --with pytest --with playwright pytest tests/test_layout.py"""
import re
import subprocess
import time
from types import SimpleNamespace

import pytest

import providers
from browser import Sandboxed, launch_chrome
from home_world import PR, ROOT
from test_home import call, h, make, models, until, w, wave  # noqa: F401 (fixtures)

BORDERS = {"rail": "Width of the list", "pane": "Width of the open item", "card": "Height of the facts of the item",
           "bottom": "Height of the bottom panes", "right": "Width of the right column"}
PARTS = ["#rail", "#lead", "#pane", "#pane .card", "#pane .log"]


def test_the_page_serves_the_layout_files_and_has_no_inline_style_or_script(h):
    cookie = call(h, "GET", h.enter().removeprefix(h.page))[2].split(";")[0]
    for name in ("layout.js", "layout.css"):
        assert call(h, "GET", f"/{name}", Cookie=cookie)[0] == 200
    html = (ROOT / "home" / "web" / "index.html").read_text()
    assert html.index('href="app.css"') < html.index('href="layout.css"')
    assert not re.search(r"<style|\sstyle=|\son\w+=|<script(?![^>]*\ssrc=)", html)


@pytest.fixture(scope="module")
def chrome():
    api = pytest.importorskip("playwright.sync_api")
    with api.sync_playwright() as p:
        try:
            browser = launch_chrome(p)
        except (api.Error, Sandboxed) as error:
            pytest.skip(f"no Chrome: {error}")
        yield browser
        browser.close()


class Window:
    def __init__(self, page):
        self.page, self.errors = page, []
        page.on("console", lambda m: self.errors.append(m.text) if m.type == "error" else None)
        page.on("pageerror", lambda e: self.errors.append(str(e)))

    def border(self, name):
        return self.page.get_by_role("separator", name=BORDERS[name])

    def box(self, selector):
        return self.page.locator(selector).bounding_box()

    def boxes(self):
        return [self.box(x) for x in PARTS]

    def sizes(self):
        return self.box("#rail")["width"], self.box("#pane")["width"], self.box("#pane .card")["height"]

    def grab(self, name, press=True):
        at = self.border(name).bounding_box()
        upright = name in ("rail", "pane", "right")
        x, y = (at["x"] + at["width"] / 2, at["y"] + 200) if upright else (at["x"] + 100, at["y"] + at["height"] / 2)
        if press:
            self.page.mouse.move(x, y)
            self.page.mouse.down()
        return x, y

    def drag(self, name, by):
        x, y = self.grab(name)
        upright = name in ("rail", "pane", "right")
        self.page.mouse.move(x + (by if upright else 0), y + (0 if upright else by), steps=5)
        self.page.mouse.up()

    def open(self, name="Login page"):
        self.page.locator("#rail button.row", has_text=name).first.click()
        self.page.locator("#pane .card").wait_for()


@pytest.fixture
def window(h, chrome):
    context = chrome.new_context(viewport={"width": 1400, "height": 800})
    x = Window(context.new_page())
    x.page.goto(h.enter())
    x.page.locator("#rail button.row").first.wait_for()
    yield x
    context.close()
    assert not x.errors  # also: no error of the page policy


def close(a, b):
    return abs(a - b) <= 1.5


def long_chat(h, chat):
    for i in range(30):
        h.chats.entry(chat, "agent", f"Part {i}. " + "This sentence is long, so the text wraps in a different way at each width. " * 6)


def item_chat(h):
    chat = h.post("talk", {"card": "app:T-1", "provider": "claude"})["chat"]
    long_chat(h, chat)
    return chat


def test_the_owner_can_stop_a_chat_that_waits_for_a_usage_limit(window, h):
    h.post("provider", {"provider": "claude"})  # Automatic would move the chat at once, with no wait
    chat = item_chat(h)
    window.open()
    stop = window.page.locator("#pane").get_by_role("button", name="Stop")
    stop.wait_for(state="hidden")
    with h.chats.lock:
        h.chats.waits.add(chat, [], False, "")
    stop.click()
    stop.wait_for(state="hidden")
    assert "wait" not in h.chats.all[chat]


def test_a_message_that_comes_while_a_chat_loads_stays(window, h):
    p, held = window.page, []
    p.route("**/api/chat?id=lead", lambda route: held.append((route, route.fetch())))  # the answer from before the message
    p.reload()
    until(lambda: p.wait_for_timeout(20) or held)  # the wait lets Playwright call the route
    h.chats.entry("lead", "agent", "This comes during the load.")
    h.windows.tell({"type": "said", "text": "sent"})  # the page gets it after the message
    p.locator("#toast.show", has_text="sent").wait_for()
    route, answer = held[0]
    route.fulfill(response=answer)
    p.locator("#lead .log", has_text="This comes during the load.").wait_for(timeout=5000)


def test_a_load_from_before_a_break_does_not_hide_the_messages_of_the_break(window, h):
    p, held = window.page, []
    p.route("**/api/chat?id=lead", lambda route: held.append((route, route.fetch())) if len(held) < 2 else route.continue_())
    p.reload()
    until(lambda: p.wait_for_timeout(20) or held)
    with h.windows.lock:  # the event stream ends, as Windows.tell ends it for a full queue
        for q in h.windows.queues:
            q.put_nowait(None)
        h.windows.queues.clear()
    h.chats.entry("lead", "agent", "This comes during the break.")
    until(lambda: p.wait_for_timeout(20) or len(held) == 2)  # the page connected again and asks again
    for route, answer in held:
        route.fulfill(response=answer)
    p.locator("#lead .log", has_text="This comes during the break.").wait_for(timeout=5000)


def test_each_border_drags_its_panel(window):
    window.open()
    rail, pane, card = window.sizes()
    window.drag("rail", 60)
    assert close(window.box("#rail")["width"], rail + 60)
    pane = window.box("#pane")["width"]
    window.drag("pane", -80)
    assert close(window.box("#pane")["width"], pane + 80)
    card = window.box("#pane .card")["height"]
    window.drag("card", -90)
    assert close(window.box("#pane .card")["height"], card - 90)
    window.drag("card", 150)
    assert close(window.box("#pane .card")["height"], card + 60)
    assert window.border("rail").get_attribute("aria-valuenow") == str(round((rail + 60) / 1400 * 100))


def test_the_normal_sizes_are_the_same_as_without_the_layout_file(window):
    window.open()
    with_it = window.boxes()
    window.page.evaluate("""() => { document.querySelector('link[href="layout.css"]').disabled = true; for (const x of document.querySelectorAll('[role=separator]')) x.hidden = true; }""")
    for a, b in zip(window.boxes(), with_it):  # Chrome measures in steps of 1/64 px
        assert all(abs(a[k] - b[k]) < 0.05 for k in a)


@pytest.mark.parametrize("name, more, less", [("rail", "ArrowRight", "ArrowLeft"), ("pane", "ArrowLeft", "ArrowRight"), ("card", "ArrowDown", "ArrowUp")])
def test_the_arrow_keys_and_a_double_click(window, name, more, less):
    window.open()
    which = list(BORDERS).index(name)
    normal = window.sizes()[which]
    window.border(name).focus()
    window.page.keyboard.press(less)
    window.page.keyboard.press(less)
    assert close(window.sizes()[which], normal - 32)
    window.page.keyboard.press(more)
    assert close(window.sizes()[which], normal - 16)
    for other in {"ArrowLeft", "ArrowRight", "ArrowUp", "ArrowDown"} - {more, less}:
        window.page.keyboard.press(other)
    assert close(window.sizes()[which], normal - 16)
    window.page.mouse.dblclick(*window.grab(name, press=False))
    assert close(window.sizes()[which], normal) and window.page.evaluate("name => localStorage.getItem(`size-${name}`)", name) is None


def assert_all_inside(window, width, height=800):
    rail, lead, pane, card, log = window.boxes()
    assert rail["width"] >= 140 and lead["width"] >= 240 and pane["width"] >= 260 and card["height"] >= 40 and log["height"] >= 60
    assert rail["x"] == 0 and pane["x"] + pane["width"] <= width + 1 and log["y"] + log["height"] < height
    write = window.box("#pane .write")
    assert write["y"] + write["height"] <= height + 1


def test_a_very_far_drag_and_a_smaller_window_keep_all_panels(window):
    window.open()
    for name, by in (("rail", 3000), ("pane", -3000), ("card", 3000)):
        window.drag(name, by)
    assert_all_inside(window, 1400)
    for name, by in (("card", -3000), ("pane", 3000), ("rail", -3000)):
        window.drag(name, by)
    assert_all_inside(window, 1400)
    assert window.sizes() == (140, 260, 40)
    window.drag("rail", 40)  # past the limit and back: no dead way
    assert close(window.box("#rail")["width"], 180)
    for name, by in (("rail", 3000), ("pane", -3000), ("card", 3000)):
        window.drag(name, by)
    window.page.set_viewport_size({"width": 1100, "height": 800})
    assert_all_inside(window, 1100)
    window.page.set_viewport_size({"width": 1100, "height": 500})
    assert_all_inside(window, 1100, 500)


def test_the_sizes_stay_after_a_reload_and_a_small_window_does_not_use_them(window):
    window.open()
    window.page.set_viewport_size({"width": 600, "height": 800})
    normal = window.boxes()
    window.page.set_viewport_size({"width": 1400, "height": 800})
    for name, by in (("rail", 70), ("pane", -60), ("card", -80)):
        window.drag(name, by)
    mine = window.sizes()
    window.page.reload()
    window.open()
    assert all(close(a, b) for a, b in zip(window.sizes(), mine))
    window.page.set_viewport_size({"width": 600, "height": 800})
    assert window.boxes() == normal and window.page.get_by_role("separator").count() == 0


@pytest.mark.parametrize("bad", ["x", "-5", "0", "Infinity", ""])
def test_a_bad_stored_value_is_not_used(window, bad):
    window.open()
    normal = window.sizes()
    window.page.evaluate("bad => { for (const name of ['rail', 'pane', 'card']) localStorage.setItem(`size-${name}`, bad); }", bad)
    window.page.reload()
    window.open()
    assert window.sizes() == normal


def test_a_drag_keeps_a_draft_and_the_focus_and_selects_no_text(h, window):
    item_chat(h)
    window.open()
    box = window.page.locator("#pane textarea")
    box.fill("half a sentence")
    for name, by in (("rail", 50), ("pane", -50), ("card", -50)):
        window.drag(name, by)
    assert box.input_value() == "half a sentence" and box.evaluate("x => x === document.activeElement")
    assert window.page.evaluate("() => String(getSelection())") == "" and window.page.evaluate("() => document.documentElement.dataset.drag") is None


# The text at the top of the visible part: which message, and how far in it (0 to 1).
TOP = """log => { const top = log.getBoundingClientRect().top; const all = [...log.querySelectorAll('.msg')]; const i = all.findIndex(m => m.getBoundingClientRect().bottom > top);
  const r = all[i].getBoundingClientRect(); return [i, (top - r.top) / r.height]; }"""


@pytest.mark.parametrize("of_chrome", ["auto", "none"])  # none: a browser that does not keep the position by itself
@pytest.mark.parametrize("name, by", [("rail", 120), ("pane", -200), ("card", 150), ("card", -100)])
def test_a_drag_keeps_the_reading_position_in_a_long_chat(h, window, name, by, of_chrome):
    item_chat(h)
    long_chat(h, "lead")
    window.open()
    logs = [window.page.locator("#lead .log"), window.page.locator("#pane .log")]
    for log in logs:
        until(lambda: log.locator(".msg").count() >= 30)
        log.evaluate("(log, v) => log.style.setProperty('overflow-anchor', v)", of_chrome)
        log.evaluate("log => { const m = log.querySelectorAll('.msg')[12]; log.scrollTop += m.getBoundingClientRect().top - log.getBoundingClientRect().top + 30; }")
    before = [log.evaluate(TOP) for log in logs]
    window.drag(name, by)
    for log, (i, share) in zip(logs, before):
        after, now = log.evaluate(TOP)
        assert after == i and abs(now - share) < 0.15


def test_a_chat_at_its_end_stays_at_its_end(h, window):
    item_chat(h)
    long_chat(h, "lead")
    window.open()
    logs = [window.page.locator("#lead .log"), window.page.locator("#pane .log")]
    for log in logs:
        until(lambda: log.locator(".msg").count() >= 30)
        log.evaluate("log => { log.scrollTop = log.scrollHeight; }")
    for name, by in (("rail", 150), ("pane", -100), ("card", 100), ("pane", 200)):
        window.drag(name, by)
        for log in logs:
            assert log.evaluate("log => log.scrollHeight - log.scrollTop - log.clientHeight") < 2


@pytest.mark.parametrize("how", ["drag", "key"])
def test_a_chat_a_bit_above_its_end_does_not_jump_to_the_end(h, window, how):
    long_chat(h, "lead")
    window.open()
    log = window.page.locator("#lead .log")
    until(lambda: log.locator(".msg").count() >= 30)
    log.evaluate("log => { log.scrollTop = log.scrollHeight - log.clientHeight - 60; }")
    if how == "drag":
        window.drag("rail", 150)  # the lead chat gets narrow, so its text gets longer
    else:
        window.border("rail").press("ArrowRight")
    assert log.evaluate("log => log.scrollHeight - log.scrollTop - log.clientHeight") > 30


def test_a_click_with_ctrl_starts_no_drag(window):
    window.open()
    sizes = window.sizes()
    window.page.keyboard.down("Control")
    window.drag("rail", 60)
    window.page.keyboard.up("Control")
    assert window.sizes() == sizes and window.page.evaluate("() => document.documentElement.dataset.drag") is None


def test_a_drag_ends_when_no_button_is_down(window):
    window.open()
    sizes = window.sizes()
    x, y = window.grab("rail")
    window.page.evaluate("([x, y]) => dispatchEvent(new PointerEvent('pointermove', { pointerId: 1, buttons: 0, clientX: x + 60, clientY: y }))", [x, y])
    assert window.sizes() == sizes and window.page.evaluate("() => document.documentElement.dataset.drag") is None
    window.page.mouse.up()


def test_an_arrow_key_with_a_modifier_does_nothing(window):
    window.open()
    sizes = window.sizes()
    window.border("rail").focus()
    for key in ("Meta", "Alt", "Control", "Shift"):
        window.page.keyboard.press(f"{key}+ArrowRight")
    assert window.sizes() == sizes


def redraw(h, w, additions):
    """The PR of the card changes, so the window draws the pane again."""
    w.set_prs([{**PR, "additions": additions}])
    for r in h.repos.values():
        r.refresh()
    h.look()


def test_the_pane_is_drawn_again_during_a_drag_and_with_the_focus_on_the_border(h, w, window):
    window.open()
    start = window.box("#pane .card")["height"]
    x, y = window.grab("card")
    window.page.mouse.move(x, y - 40)
    window.page.locator("#pane .card").evaluate("card => { card.dataset.old = 1; }")
    redraw(h, w, 41)
    window.page.wait_for_function("() => !document.querySelector('#pane .card[data-old]')")
    window.page.mouse.move(x, y - 90)
    window.page.mouse.up()
    assert close(window.box("#pane .card")["height"], start - 90)
    window.border("card").focus()
    window.page.locator("#pane .card").evaluate("card => { card.dataset.old = 1; }")
    redraw(h, w, 42)
    window.page.wait_for_function("() => !document.querySelector('#pane .card[data-old]')")
    assert window.border("card").evaluate("x => x === document.activeElement")


def test_the_item_that_agents_work_on_has_the_border_too(h, wave, window):
    wave("T-2: runs: impl-1")
    window.page.reload()
    window.open("Delete old files")
    window.page.locator("#pane .card .facts").wait_for()
    start = window.box("#pane .card")["height"]
    window.drag("card", 80)
    assert close(window.box("#pane .card")["height"], start + 80)


@pytest.fixture
def terminal_dialog(monkeypatch):
    dialog = SimpleNamespace(asked=[], allowed=True)
    run = subprocess.run

    def answer(args, *a, **kw):
        if args[0] == "osascript":
            dialog.asked.append(1)
            return subprocess.CompletedProcess(args, 0 if dialog.allowed else 1,
                                               "button returned:Allow" if dialog.allowed else "")
        return run(args, *a, **kw)

    monkeypatch.setattr(subprocess, "run", answer)
    return dialog


@pytest.fixture
def shells(h, tmp_path, monkeypatch, terminal_dialog):
    """The pane of these tests is a real terminal, with an empty home folder.
    A test names it before `window`: the page then closes first, so it asks nothing about a stopped terminal."""
    monkeypatch.setenv("HOME", str(make(tmp_path / "me")))
    yield
    h.terminals.stop()


def open_terminal(window):
    window.page.locator("#lead .head").get_by_role("button", name="Terminal").click()
    window.page.locator("#dock .xterm-rows").wait_for()


def test_large_facts_leave_room_for_the_terminal(h, shells, window):
    item_chat(h)
    window.open()
    window.drag("card", 3000)
    open_terminal(window)
    assert window.box("#dock .screens")["height"] > 90  # the browser divides the space in parts of a pixel
    assert_all_inside(window, 1400)


def test_a_long_draft_in_a_low_window_stays_inside_with_the_terminal_open(h, shells, window):
    item_chat(h)
    window.open()
    open_terminal(window)
    window.page.set_viewport_size({"width": 1400, "height": 600})
    window.page.fill("#pane textarea", "\n".join(["a line"] * 10))
    assert_all_inside(window, 1400, 600)


def test_an_open_line_and_a_selected_text_stay_while_the_agent_writes(window, h):
    chat = h.post("talk", {"card": "app:T-1", "provider": "claude"})["chat"]
    h.chats.entry(chat, "agent", "An older message.")
    for text in ("Read a.py", "Read b.py"):
        h.chats.entry(chat, "tool", text)
    window.open()
    log = window.page.locator("#pane .log")
    steps = log.locator("details.steps")
    steps.locator("summary").click()
    window.page.evaluate("getSelection().selectAllChildren([...document.querySelectorAll('#pane .log p')].find((p) => p.textContent === 'An older message.'))")
    h.windows.tell({"type": "delta", "chat": chat, "text": "It wri"})
    log.get_by_text("It wri").wait_for()
    h.windows.tell({"type": "delta", "chat": chat, "text": "tes"})
    log.get_by_text("It writes").wait_for()
    selected = window.page.evaluate("getSelection().toString().trim()")
    h.chats.entry(chat, "tool", "Read c.py")
    log.get_by_text("3 steps: Read c.py").wait_for()
    assert selected == "An older message." and steps.count() == 1 and steps.evaluate("(x) => x.open") and steps.locator("p").all_inner_texts() == ["Read a.py", "Read b.py", "Read c.py"]


def terminal_beside_long_chats(h, window):
    item_chat(h)
    long_chat(h, "lead")
    window.open()
    open_terminal(window)


def height(window, selector):
    return window.box(selector)["height"]


def test_the_terminal_pane_has_a_border_at_the_bottom_and_at_the_right(h, shells, window):
    window.open()
    assert window.page.get_by_role("separator", name=BORDERS["bottom"]).count() == 0  # closed pane: no border
    open_terminal(window)  # an item is open -> the pane is at the bottom
    start = height(window, "#bottom")
    window.drag("bottom", -60)
    assert close(height(window, "#bottom"), start + 60)
    window.border("bottom").press("ArrowUp")
    assert close(height(window, "#bottom"), start + 76)
    window.page.reload()
    window.open()
    window.page.locator("#bottom #dock").wait_for()  # the terminal is still there
    assert close(height(window, "#bottom"), start + 76)
    window.page.mouse.dblclick(*window.grab("bottom", press=False))
    assert close(height(window, "#bottom"), start)
    window.page.locator("#dock").get_by_role("button", name="Move to the right").click()
    wide = window.box("#right")["width"]
    window.drag("right", 30)
    assert close(window.box("#right")["width"], wide - 30)


def test_the_bottom_border_keeps_the_reading_position(h, shells, window):
    terminal_beside_long_chats(h, window)
    log = window.page.locator("#lead .log")
    log.evaluate("log => { log.scrollTop = 900; }")
    before = log.evaluate(TOP)
    window.drag("bottom", -80)
    after = log.evaluate(TOP)
    assert after[0] == before[0] and abs(after[1] - before[1]) < 0.15


def test_a_very_far_drag_of_the_bottom_border_leaves_each_part(h, shells, window):
    terminal_beside_long_chats(h, window)
    for by in (3000, -3000):
        window.drag("bottom", by)
        assert window.border("bottom").evaluate("x => x.checkVisibility()")
        assert height(window, "#bottom") >= 139 and height(window, "#lead") >= 359 and height(window, "#lead .log") >= 60


GROUPS = {"usage": "Height of the usage of your plans", "Waiting on you": "Height of Waiting on you", "Repos": "Height of Repos", "Chats": "Height of Chats"}


def list_with_groups(h, w, window):
    w.set_usage([{"kind": "session", "percent": 5, "resets_at": None}], None)
    h.check_accounts()
    h.usage.look(h.signed_in())
    for i in range(8):
        h.post("new", {"repo": "app", "provider": "claude"})
        time.sleep(0.002)  # the id of a new chat is its time in ms
    window.page.reload()
    window.page.locator("#rail .usage h2").first.wait_for()
    window.page.locator('#rail [data-group="Chats"]').wait_for()
    window.page.locator("#lead .head select").wait_for()  # the last part of the first draw: the list can draw before it


def group(window, name):
    return window.page.locator(f'#rail [data-group="{name}"]')


def box(part):
    return until(part.bounding_box)  # no box when the list draws again during the measure


def drag_group(window, name, by):
    border = window.page.get_by_role("separator", name=GROUPS[name])
    border.scroll_into_view_if_needed()
    at = border.bounding_box()
    window.page.mouse.move(at["x"] + 50, at["y"])
    window.page.mouse.down()
    window.page.mouse.move(at["x"] + 50, at["y"] + by, steps=5)
    window.page.mouse.up()


def test_each_group_of_the_list_has_a_border(h, w, window):
    list_with_groups(h, w, window)
    for name in GROUPS:
        normal = group(window, name).bounding_box()["height"]
        drag_group(window, name, 40)  # longer than its content: it has that height
        assert close(group(window, name).bounding_box()["height"], normal + 40), name
        drag_group(window, name, -3000)
        assert close(group(window, name).bounding_box()["height"], 19), name
        drag_group(window, name, 60)
        assert close(group(window, name).bounding_box()["height"], 79), name
        drag_group(window, name, 3000)  # the border stays in the window
        at = window.page.get_by_role("separator", name=GROUPS[name]).bounding_box()
        assert 0 < at["y"] < 800, name
        window.page.mouse.dblclick(at["x"] + 50, at["y"])
        assert close(group(window, name).bounding_box()["height"], normal), name


def test_the_border_of_a_group_follows_the_pointer_at_the_end_of_the_list(h, w, window):
    list_with_groups(h, w, window)
    window.page.set_viewport_size({"width": 1400, "height": 450})
    rail = window.page.locator("#rail")
    for name in ("Chats", "Repos"):
        rail.evaluate("x => { x.scrollTop = x.scrollHeight; }")
        assert rail.evaluate("x => x.scrollTop") > 20
        border = window.page.get_by_role("separator", name=GROUPS[name])
        start, tall = border.bounding_box()["y"], group(window, name).bounding_box()["height"]
        drag_group(window, name, -20)
        assert close(group(window, name).bounding_box()["height"], tall - 20), name
        assert close(border.bounding_box()["y"], start - 20), name
    rail.evaluate("x => { x.scrollTop = 0; }")  # the empty space goes away when it is off the screen
    until(lambda: not rail.evaluate("x => x.style.paddingBottom"))


@pytest.mark.parametrize("how", ["drag", "key"])
def test_a_group_taller_than_the_window_scrolls_inside_and_its_border_does_not_jump(h, w, window, how):
    list_with_groups(h, w, window)
    window.page.set_viewport_size({"width": 1400, "height": 300})
    chats = group(window, "Chats")
    until(lambda: chats.evaluate("g => g.scrollHeight > g.clientHeight"))  # the page draws the new size a moment later
    tall = box(chats)["height"]
    assert close(tall, 260)
    window.page.locator("#rail").evaluate("x => { x.scrollTop = x.scrollHeight; }")
    border = window.page.get_by_role("separator", name=GROUPS["Chats"])
    start = box(border)["y"]
    by = 5 if how == "drag" else 16
    if how == "drag":
        drag_group(window, "Chats", -by)
    else:
        border.press("ArrowUp")
    assert close(box(chats)["height"], tall - by)
    assert close(box(border)["y"], start - by)


@pytest.mark.parametrize("width, high", [(1000, 600), (900, 500), (1400, 500)])
def test_an_open_terminal_pane_with_no_set_size_keeps_its_smallest_height(h, shells, window, width, high):
    item_chat(h)
    window.page.set_viewport_size({"width": width, "height": high})
    open_terminal(window)
    window.open()
    window.page.locator("#bottom #dock").wait_for()
    assert height(window, "#dock .screens") >= 47.9


@pytest.mark.parametrize("width", [800, 1400])
def test_no_group_of_the_list_draws_over_another_one(h, w, window, width):
    list_with_groups(h, w, window)
    window.page.set_viewport_size({"width": width, "height": 450})
    window.drag("rail", -3000)
    boxes = window.page.locator("#rail > [data-group]").evaluate_all("all => all.filter(x => !x.hidden).map(x => [x.getBoundingClientRect().top, x.getBoundingClientRect().bottom, x.scrollHeight - x.clientHeight, x.scrollWidth - x.clientWidth])")
    assert all(a[1] <= b[0] + 1 for a, b in zip(boxes, boxes[1:])), boxes
    # A group scrolls only when it is at its largest height: the window less 40px.
    assert all(wide <= 1 and (tall <= 1 or close(bottom - top, 410)) for top, bottom, tall, wide in boxes), boxes


def test_a_redraw_of_the_list_keeps_the_sizes_the_scroll_and_the_focus(h, w, window):
    list_with_groups(h, w, window)
    drag_group(window, "Chats", -3000)
    drag_group(window, "Chats", 80)
    chats = group(window, "Chats")
    chats.evaluate("g => { g.scrollTop = 40; g.dataset.old = 1; }")
    border = window.page.get_by_role("separator", name=GROUPS["Chats"])
    border.focus()
    h.post("new", {"repo": "app", "provider": "claude"})
    window.page.wait_for_function("() => !document.querySelector('#rail [data-group][data-old]')")
    assert close(chats.bounding_box()["height"], 99) and chats.evaluate("g => g.scrollTop") == 40
    assert border.evaluate("x => x === document.activeElement")
    border.press("ArrowDown")
    assert close(chats.bounding_box()["height"], 115)
    window.page.reload()
    until(lambda: (box := chats.bounding_box()) and close(box["height"], 115))  # no box before the list is drawn
    window.page.set_viewport_size({"width": 600, "height": 800})
    window.page.locator("#tabs button").first.click()
    assert chats.bounding_box()["height"] > 200 and window.page.get_by_role("separator").count() == 0


@pytest.mark.parametrize("width", [721, 1000, 1080])
def test_a_middle_window_has_each_border_between_two_visible_parts(h, w, shells, window, width):
    item_chat(h)
    list_with_groups(h, w, window)
    window.page.set_viewport_size({"width": width, "height": 800})
    open_terminal(window)
    window.open()
    assert window.page.get_by_role("separator", name=BORDERS["pane"]).count() == 0
    window.page.locator("#bottom #dock").wait_for()
    for name, selector, by, side, want in (("rail", "#rail", -60, "width", -60), ("card", "#pane .card", -50, "height", -50), ("bottom", "#bottom", -40, "height", 40)):
        start = window.box(selector)[side]
        window.drag(name, by)
        assert close(window.box(selector)[side], start + want), name
    start = group(window, "Chats").bounding_box()["height"]
    drag_group(window, "Chats", -50)
    assert close(group(window, "Chats").bounding_box()["height"], start - 50)
    for name, by in (("rail", 3000), ("card", 3000), ("bottom", -3000)):
        window.drag(name, by)
    assert window.box("#pane")["width"] >= 260 and height(window, "#pane .log") >= 60 and height(window, "#pane .card") >= 40
    assert window.box("#pane .write")["y"] + height(window, "#pane .write") <= 801
    window.page.keyboard.press("Escape")
    window.page.locator("#lead .head").get_by_role("button", name="Terminal").wait_for()
    assert window.box("#lead")["width"] >= 240 and window.border("bottom").evaluate("x => x.checkVisibility()")


# ---------------------------------------------------------------- the top bar of a chat

# What is in the bar. row: is it on the row of the last button. Also the box of each entry, and if something covers it.
BAR = """(part) => {
  const head = document.querySelector(part + " .head"), all = [...head.querySelectorAll("button, select, .with, .why:not(:empty)")];
  const last = [...head.querySelectorAll(".tools button")].at(-1), select = head.querySelector("select"), compact = all.find((x) => x.textContent === "Compact");
  const row = (x) => { const a = x.getBoundingClientRect(), b = last.getBoundingClientRect(); return Math.abs(a.top + a.height / 2 - b.top - b.height / 2) < 4; };
  const boxes = all.filter((x) => !x.matches(".with")).map((x) => x.getBoundingClientRect()), outer = document.querySelector(part).getBoundingClientRect();
  const pad = getComputedStyle(head), room = head.clientWidth - parseFloat(pad.paddingLeft) - parseFloat(pad.paddingRight);
  const buttons = [...head.querySelectorAll("button")], gap = parseFloat(getComputedStyle(head.querySelector(".buttons")).columnGap);
  return {
    row: [select, compact].map(row),
    fits: buttons.reduce((n, x) => n + x.getBoundingClientRect().width + gap, -gap) <= room, // room for all buttons on one row
    together: new Set([...head.querySelectorAll("button")].map((x) => Math.round(x.getBoundingClientRect().top))).size === 1,
    inside: boxes.every((r) => r.width > 0 && r.left >= outer.left - 0.5 && r.right <= outer.right + 0.5),
    apart: boxes.every((a, i) => boxes.slice(i + 1).every((b) => a.right <= b.left + 0.5 || b.right <= a.left + 0.5 || a.bottom <= b.top + 0.5 || b.bottom <= a.top + 0.5)),
    whole: [...head.querySelectorAll("button")].every((x) => x.scrollWidth <= x.clientWidth + 1),
    text: head.querySelector(".with").textContent,
  };
}"""


def open_chat(h, window, kind):
    if kind == "lead":
        chat = "lead"
    elif kind == "item":
        chat = item_chat(h)
        window.open()
    else:
        chat = h.post("new", {"repo": "app", "provider": "claude"})["chat"]
        window.page.reload()
        window.page.locator("#rail button.row", has_text=h.chats.about(chat)["title"]).first.click()
    part = "#lead" if kind == "lead" else "#pane"
    window.page.locator(f"{part} .head select").wait_for()
    return chat, part


@pytest.mark.parametrize("kind", ["lead", "item", "work"])
def test_the_model_and_compact_are_in_the_top_bar(h, window, kind):
    window.page.set_viewport_size({"width": 2200, "height": 800})
    _, part = open_chat(h, window, kind)
    bar = window.page.locator(f"{part} .head")
    assert bar.get_by_role("combobox", name="Model of this chat").count() == 1 and bar.get_by_role("button", name="Compact").count() == 1
    assert window.page.locator(f"{part} .write").get_by_role("combobox").count() == 0 and window.page.locator(f"{part} .write").get_by_role("button", name="Compact").count() == 0
    got = window.page.evaluate(BAR, part)
    assert got["row"] == [kind == "lead", True] and got["inside"] and got["apart"] and got["whole"] and got["together"], got
    assert got["text"].startswith("Claude ·") and "selected, starts with your next message" in got["text"], got
    window.page.set_viewport_size({"width": 1280, "height": 800})  # the model can go to its own row, and all buttons stay on one
    got = window.page.evaluate(BAR, part)
    assert got["row"][1] and got["together"] and got["apart"], got


@pytest.mark.parametrize("width", [380, 721, 900, 1400])
def test_a_narrow_top_bar_cuts_no_button_and_puts_none_on_another(h, window, width):
    item_chat(h)
    window.open()
    window.page.set_viewport_size({"width": width, "height": 800})
    if width > 720:
        window.drag("rail", 3000)
    for part, tab in (("#pane", "pane"), ("#lead", "lead")):
        if part == "#lead" and width <= 1080:
            window.page.keyboard.press("Escape")
            if width <= 720:
                window.page.locator("#tabs button", has_text=re.compile("lead", re.I)).click()
        window.page.locator(f"{part} .head select").wait_for()
        got = window.page.evaluate(BAR, part)
        assert got["inside"] and got["apart"] and got["whole"], (part, got)
        assert got["row"][1] or not got["fits"], (part, got)  # Compact stays beside the other buttons. No room -> the buttons wrap


def test_the_model_list_and_the_focus_stay_when_the_window_draws_again(h, w, window):
    item_chat(h)
    window.open()
    for n, part in enumerate(("#pane", "#lead")):
        select = window.page.locator(f"{part} .head select")
        select.focus()
        select.evaluate("x => { x.dataset.same = 1; window.gone = 0; new MutationObserver((all) => { for (const m of all) for (const n of m.removedNodes) if (n === x || n.contains?.(x)) window.gone += 1; }).observe(document.body, { childList: true, subtree: true }); }")
        window.page.locator("#pane .card").evaluate("card => { card.dataset.old = 1; }")
        redraw(h, w, 41 + n)
        window.page.wait_for_function("() => !document.querySelector('#pane .card[data-old]')")
        assert select.evaluate("x => x === document.activeElement && x.dataset.same === '1' && window.gone === 0"), part
        assert window.page.locator(f"{part} .head select").count() == 1


def test_compact_in_the_top_bar_runs_or_says_that_it_waits(h, w, window, monkeypatch):
    monkeypatch.setenv("COMPACT", "wait")
    monkeypatch.setattr("chats.SETTLE", 0)  # a press at a pause starts it at once
    item_chat(h)
    window.open()
    h.post("send", {"chat": "lead", "text": "hello"})
    until(lambda: not h.chats.about("lead")["busy"])
    bar = window.page.locator("#lead .head")
    bar.get_by_role("button", name="Compact").click()
    bar.get_by_text("Compacts now").wait_for()
    assert bar.get_by_role("button", name="Compact").is_disabled()
    h.post("interrupt", {"chat": "lead"})
    bar.get_by_text("Compacts now").wait_for(state="detached")
    h.post("send", {"chat": "lead", "text": "WAIT"})
    window.page.locator("#lead").get_by_role("button", name="Stop").wait_for()
    bar.get_by_role("button", name="Compact").click()
    bar.get_by_text("Compact is queued").wait_for()
    window.page.reload()
    bar.get_by_text("Compact is queued").wait_for()
    assert bar.get_by_role("button", name="Compact").is_enabled()
    window.page.locator("#lead").get_by_role("button", name="Stop").click()
    bar.get_by_text("Compact is queued").wait_for(state="detached")


@pytest.mark.parametrize("provider", list(providers.PROVIDERS))
def test_stop_drops_a_compaction_that_waits_only_for_a_background_command(h, window, provider):
    chat = h.post("talk", {"card": "app:T-1", "provider": provider})["chat"]
    long_chat(h, chat)
    window.open()
    h.post("send", {"chat": chat, "text": "BACKGROUND"})
    until(lambda: chat in h.chats.live and h.chats.live[chat]["client"].background and not h.chats.about(chat)["busy"])
    window.page.locator("#rail button.row", has_text=h.chats.about(chat)["title"]).first.click()
    pane = window.page.locator("#pane")
    stop = pane.get_by_role("button", name="Stop")
    pane.locator(".head").get_by_role("button", name="Compact").click()
    pane.locator(".head").get_by_text("Compact is queued").wait_for()
    stop.click()
    pane.locator(".head").get_by_text("Compact is queued").wait_for(state="detached")
    stop.wait_for(state="hidden")
    assert chat not in h.chats.queued


def test_the_model_list_in_the_top_bar_changes_the_model(h, models, window):
    select = window.page.locator("#lead .head select")
    select.select_option("sonnet")
    until(lambda: h.chats.about("lead")["model"] == "sonnet")
    window.page.locator("#lead .head").get_by_text("selected, starts with your next message").wait_for()


def test_a_status_message_does_not_separate_compact_and_the_other_actions(h, window):
    h.post("send", {"chat": item_chat(h), "text": "ASK"})
    window.open()
    head = window.page.locator("#pane .head")
    head.get_by_role("button", name="Compact").click()
    head.get_by_text("Compact is queued").wait_for()
    got = window.page.evaluate(BAR, "#pane")
    assert got["row"] == [False, True] and got["together"] and got["apart"], got
    # Make the panel only as wide as the buttons need. The long status must not move one of them.
    spare = head.evaluate("""head => {
      const row = head.querySelector(".buttons"), all = [...row.querySelectorAll("button")];
      return head.querySelector(".tools").getBoundingClientRect().width - all.reduce((n, x) => n + x.getBoundingClientRect().width, 0) - (all.length - 1) * parseFloat(getComputedStyle(row).columnGap);
    }""")
    window.drag("pane", spare - 4)
    got = window.page.evaluate(BAR, "#pane")
    assert got["together"] and got["apart"] and got["whole"] and got["inside"], got


@pytest.mark.parametrize("kind", ["item", "work"])
def test_side_chat_width_and_control_rows(h, window, kind):
    _, part = open_chat(h, window, kind)
    assert close(window.box(part)["width"], 520)
    for width in (2200, 1400, 721, 380):
        window.page.set_viewport_size({"width": width, "height": 800})
        head = window.page.locator("#pane .head")
        assert head.evaluate("""(head, wide) => {
          const title = head.querySelector("h2").parentElement.getBoundingClientRect();
          const model = head.querySelector(".with").getBoundingClientRect();
          const actions = [...head.querySelectorAll("button")].map(x => x.getBoundingClientRect());
          const select = head.querySelector("select").getBoundingClientRect();
          const status = head.querySelector(".with [role=status]").getBoundingClientRect();
          const sameRow = (a, b) => Math.abs(a.top + a.height / 2 - b.top - b.height / 2) < 4;
          return title.bottom <= model.top && actions.every(x => model.bottom <= x.top) &&
            (!wide || sameRow(select, status) && actions.every(x => sameRow(x, actions[0]))) &&
            head.scrollWidth <= head.clientWidth && document.documentElement.scrollWidth <= innerWidth;
        }""", width >= 1400)
        got = window.page.evaluate(BAR, part)
        assert got["inside"] and got["apart"] and got["whole"], got


def test_a_long_model_status_stays_on_the_row_of_the_model_list(h, window):
    open_chat(h, window, "item")
    assert window.page.locator("#pane .head").evaluate("""head => {
      const select = head.querySelector("select"), status = head.querySelector(".with [role=status]");
      status.textContent = "gpt-5.6-codex-max is in use, the new model starts after this turn";
      const a = select.getBoundingClientRect(), b = status.getBoundingClientRect();
      return b.left >= a.right && b.top < a.bottom && a.top < b.bottom && head.scrollWidth <= head.clientWidth;
    }""")
