"""The borders that the owner drags in shipit home (home/web/layout.js), in a real browser. Run: uv run --with pytest --with playwright pytest tests/test_layout.py"""
import re

import pytest

from browser import Sandboxed, launch_chrome
from home_world import PR, ROOT
from test_home import call, h, until, w, wave  # noqa: F401 (fixtures)

BORDERS = {"rail": "Width of the list", "pane": "Width of the open item", "card": "Height of the facts of the item"}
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
        x, y = (at["x"] + at["width"] / 2, at["y"] + 200) if name != "card" else (at["x"] + 100, at["y"] + 2)
        if press:
            self.page.mouse.move(x, y)
            self.page.mouse.down()
        return x, y

    def drag(self, name, by):
        x, y = self.grab(name)
        self.page.mouse.move(x + (by if name != "card" else 0), y + (by if name == "card" else 0), steps=5)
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
    assert rail["width"] >= 200 and lead["width"] >= 320 and pane["width"] >= 360 and card["height"] >= 72 and log["height"] >= 120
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
    assert window.sizes() == (200, 360, 72)
    window.drag("rail", 40)  # past the limit and back: no dead way
    assert close(window.box("#rail")["width"], 240)
    for name, by in (("rail", 3000), ("pane", -3000), ("card", 3000)):
        window.drag(name, by)
    window.page.set_viewport_size({"width": 1100, "height": 800})
    assert_all_inside(window, 1100)
    window.page.set_viewport_size({"width": 1100, "height": 500})
    assert_all_inside(window, 1100, 500)


def test_the_sizes_stay_after_a_reload_and_a_small_window_does_not_use_them(window):
    window.open()
    normal = {}
    for width in (1000, 600):
        window.page.set_viewport_size({"width": width, "height": 800})
        normal[width] = window.boxes()
    window.page.set_viewport_size({"width": 1400, "height": 800})
    for name, by in (("rail", 70), ("pane", -60), ("card", -80)):
        window.drag(name, by)
    mine = window.sizes()
    window.page.reload()
    window.open()
    assert all(close(a, b) for a, b in zip(window.sizes(), mine))
    for width in (1000, 600):
        window.page.set_viewport_size({"width": width, "height": 800})
        assert window.boxes() == normal[width] and window.page.get_by_role("separator").count() == 0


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


def terminal_of_the_item(h, window):
    chat = item_chat(h)
    for i in range(30):
        run(h, chat, i)
    window.open()
    window.page.locator("#pane").get_by_role("button", name="Terminal").click()
    term = window.page.locator("#pane .term")
    until(lambda: term.locator("article").count() >= 30)
    return chat, term


def run(h, chat, i):
    name = h.chats.path(chat).stem
    h.chats.command(chat, h.chats.commands.start(name, f"c{i}", f"echo {i}"))
    h.chats.command(chat, h.chats.commands.end(name, f"c{i}", "ok", f"{i}\n", 0))


def test_large_facts_leave_room_for_the_terminal(h, window):
    window.open()
    window.drag("card", 3000)
    terminal_of_the_item(h, window)
    assert window.box("#pane .term-place")["height"] > 119  # the browser divides the space in parts of a pixel
    assert_all_inside(window, 1400)


def test_a_long_draft_in_a_low_window_stays_inside_with_the_terminal_open(h, window):
    window.open()
    terminal_of_the_item(h, window)
    window.page.set_viewport_size({"width": 1400, "height": 600})
    window.page.fill("#pane textarea", "\n".join(["a line"] * 10))
    assert_all_inside(window, 1400, 600)


def test_a_terminal_at_its_end_stays_at_its_end(h, window):
    chat, term = terminal_of_the_item(h, window)
    end = "term => term.scrollHeight - term.scrollTop - term.clientHeight"
    term.evaluate("term => { term.scrollTop = term.scrollHeight; }")
    window.border("card").focus()
    for _ in range(12):
        window.page.keyboard.press("ArrowDown")
    assert term.evaluate(end) < 2
    run(h, chat, 30)
    until(lambda: term.locator("article").count() == 31)
    assert term.evaluate(end) < 2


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
