"""Free tests of the terminals of shipit home: real shells in a pty. Run: uv run --with pytest --with playwright pytest tests/test_home_terminals.py"""
import base64
import fcntl
import hashlib
import hmac
import http.client
import json
import re
import signal
import struct
import subprocess
import sys
import termios
import time

import pytest

from home_world import ROOT
from test_home import call, h, make, until, w  # noqa: F401 (fixtures)
from test_layout import Window, chrome, terminal_dialog  # noqa: F401 (fixture)

import pty_modes  # noqa: E402
import pty_processes  # noqa: E402
import pty_session  # noqa: E402
import restart  # noqa: E402
import server  # noqa: E402
import terminals  # noqa: E402
from chats import LEAD  # noqa: E402
from terminals import Terminals  # noqa: E402

WEB = ROOT / "home" / "web"


@pytest.fixture
def home(tmp_path, monkeypatch):
    """An empty home folder with a made-up prompt, so no test reads the files of the owner."""
    folder = make(tmp_path / "me")
    (folder / ".zshrc").write_text("PROMPT='me@mac app %% '\n")
    monkeypatch.setenv("HOME", str(folder))
    return folder


@pytest.fixture
def ts(home):
    x = Terminals(lambda list_: None)
    yield x
    x.stop()


def output(t, key):
    return bytes(t.get(key).data).decode(errors="replace")


def ready(t, key):
    """The shell reads its input now."""
    until(lambda: "% " in output(t, key) or "$ " in output(t, key))
    until(lambda: not t.running())


def type_in(t, key, text):
    t.get(key).write(text.encode())


def alive(pid):
    r = subprocess.run(["/bin/ps", "-o", "stat=", "-p", str(pid)], capture_output=True, text=True)
    return bool(r.stdout.strip()) and "Z" not in r.stdout


def pid_in(file):
    return int(until(lambda: file.exists() and file.read_text().strip()))


# A program that ignores SIGHUP and writes its pid.
STUBBORN = "sh -c 'trap \"\" HUP; echo $$ > {}; while :; do sleep 1; done'"


def test_a_given_command_runs_in_a_given_folder(ts, tmp_path):
    key = ts.open(tmp_path, "app", command=["/bin/sh", "-c", "pwd; echo end-of-$((1+1)); sleep 30"])
    until(lambda: "end-of-2" in output(ts, key))
    assert str(tmp_path.resolve()) in output(ts, key) and ts.running()


def test_the_login_shell_runs_in_the_folder_with_a_new_environment(ts, tmp_path, monkeypatch):
    for name in ("IRS_HOME_TOKEN", "ANTHROPIC_API_KEY", "GH_TOKEN"):
        monkeypatch.setenv(name, "secret-value")
    key = ts.open(tmp_path, "app")
    ready(ts, key)
    type_in(ts, key, "env; pwd; echo login=$options[login] 0=$0; echo done-$((1+1))\r")
    until(lambda: "done-2" in output(ts, key))
    text = output(ts, key)
    assert str(tmp_path.resolve()) in text and "TERM=xterm-256color" in text
    # Ubuntu without the locale en_US: its login profile sets C.UTF-8
    assert "LANG=en_US.UTF-8" in text or (sys.platform == "linux" and "LANG=C.UTF-8" in text)
    assert "secret-value" not in text and "IRS_" not in text
    if pty_session.login_shell().endswith("zsh"):
        assert "login=on" in text


def test_two_terminals_are_apart_and_their_names_count(ts, tmp_path):
    one, two = ts.open(tmp_path, "app"), ts.open(tmp_path, "app")
    assert [x["title"] for x in ts.list()] == ["app 1", "app 2"]
    ready(ts, one)
    ts.close(one)
    assert [x["id"] for x in ts.list()] == [two]
    with pytest.raises(ValueError, match="closed"):
        ts.get(one)


def test_ctrl_c_and_a_new_size_reach_the_program(ts, tmp_path):
    key = ts.open(tmp_path, "app", 100, 30)
    ready(ts, key)
    type_in(ts, key, "stty size; sleep 60\r")
    until(lambda: "30 100" in output(ts, key) and ts.running())
    type_in(ts, key, "\x03")
    until(lambda: not ts.running())
    ts.get(key).resize(132, 41)
    type_in(ts, key, "stty size\r")
    until(lambda: "41 132" in output(ts, key))
    for wrong in ((0, 10), (10, 5000), ("x", 1)):
        with pytest.raises(ValueError):
            ts.get(key).resize(*wrong)


def test_close_ends_the_shell_and_also_programs_that_ignore_sighup(ts, tmp_path):
    key = ts.open(tmp_path, "app")
    ready(ts, key)
    shell = ts.get(key).pid
    type_in(ts, key, STUBBORN.format(tmp_path / "back") + " &\r")
    back = pid_in(tmp_path / "back")
    type_in(ts, key, "nohup " + STUBBORN.format(tmp_path / "nohup") + " >/dev/null 2>&1 &\r")
    nohup = pid_in(tmp_path / "nohup")
    type_in(ts, key, STUBBORN.format(tmp_path / "front") + "\r")
    front = pid_in(tmp_path / "front")
    ts.close(key)
    assert not any(alive(p) for p in (shell, back, nohup, front))


def test_with_no_list_of_processes_close_still_ends_the_session(home, tmp_path, monkeypatch):
    fake = tmp_path / "no-ps.py"
    fake.write_text(f"""import runpy, sys
sys.path.insert(0, {str(ROOT / 'home')!r})
import pty_processes
pty_processes.PS = "/no/ps"
runpy.run_path({str(pty_session.GUARD)!r}, run_name="__main__")
""")
    monkeypatch.setattr(pty_session, "GUARD", fake)
    ts = Terminals(lambda list_: None)
    key = ts.open(tmp_path, "app")
    ready(ts, key)
    type_in(ts, key, STUBBORN.format(tmp_path / "back") + " &\r" + STUBBORN.format(tmp_path / "front") + "\r")
    pids = [ts.get(key).pid, pid_in(tmp_path / "back"), pid_in(tmp_path / "front")]
    ts.close(key)
    until(lambda: not any(alive(p) for p in pids))


@pytest.mark.parametrize("command", ["sleep 60", "sleep 60 &", "nohup sleep 60 >/dev/null 2>&1 &", "exec sleep 60"])
def test_a_program_besides_the_shell_is_busy(ts, tmp_path, command):
    key = ts.open(tmp_path, "app")
    ready(ts, key)
    assert not ts.running()
    type_in(ts, key, command + "\r")
    until(ts.running)
    time.sleep(0.5)
    assert ts.running()


def test_a_job_that_stays_after_the_shell_ended_is_busy_until_close(ts, tmp_path):
    key = ts.open(tmp_path, "app")
    ready(ts, key)
    type_in(ts, key, "nohup " + STUBBORN.format(tmp_path / "job") + " >/dev/null 2>&1 &\r")
    job = pid_in(tmp_path / "job")
    type_in(ts, key, "exit\r")
    type_in(ts, key, "exit\r")  # zsh asks one time when jobs run
    until(lambda: ts.list()[0]["ended"])
    assert ts.running() and alive(job)
    ts.close(key)
    assert not alive(job)


def test_not_known_counts_as_busy(ts, tmp_path, monkeypatch):
    ready(ts, ts.open(tmp_path, "app"))
    monkeypatch.setattr(pty_processes, "PS", str(tmp_path / "no-ps"))
    assert ts.running()


def test_an_idle_terminal_lets_the_app_restart_and_a_background_job_does_not(h, home):
    assert not restart.waits(h)
    key = h.post("terminal_open", {"repo": "app", "cols": 80, "rows": 24})["id"]
    try:
        ready(h.terminals, key)
        assert not restart.waits(h)
        h.post("terminal_input", {"id": key, "data": "sleep 60 &\r"})
        until(lambda: restart.waits(h))
    finally:
        h.terminals.stop()
    assert not restart.waits(h) and h.terminals.list() == []


@pytest.mark.parametrize("how", [signal.SIGKILL, signal.SIGTERM])
def test_a_crash_or_a_signal_of_the_app_ends_all_terminals(home, tmp_path, how):
    code = f"""import sys, time, signal
sys.path.insert(0, {str(ROOT / 'home')!r})
from terminals import Terminals
t = Terminals(lambda l: None)
key = t.open({str(tmp_path)!r}, "app")
time.sleep(1)
t.get(key).write({(STUBBORN.format(tmp_path / 'job') + ' &' + chr(13) + STUBBORN.format(tmp_path / 'front') + chr(13)).encode()!r})
print(t.get(key).pid, flush=True)
time.sleep(60)
"""
    app = subprocess.Popen([sys.executable, "-c", code], stdout=subprocess.PIPE, text=True, start_new_session=True)
    pids = [int(app.stdout.readline()), pid_in(tmp_path / "job"), pid_in(tmp_path / "front")]
    app.send_signal(how)
    app.wait()
    until(lambda: not any(alive(p) for p in pids))


@pytest.mark.parametrize("command", [None, ["/bin/sh", "-c", "exit 0"]], ids=["typed exit", "ends at once"])
def test_the_pid_of_an_ended_shell_stays_taken_until_close(ts, tmp_path, command):
    """So Close ends no other program that got the same pid."""
    key = ts.open(tmp_path, "app", command=command)
    shell = ts.get(key).pid
    if command is None:
        ready(ts, key)
        type_in(ts, key, "exit\r")
    until(lambda: ts.list()[0]["ended"])
    stat = ["/bin/ps", "-o", "stat=", "-p", str(shell)]
    assert subprocess.run(stat, capture_output=True, text=True).stdout.startswith("Z") and not ts.running()
    ts.close(key)
    until(lambda: not subprocess.run(stat, capture_output=True, text=True).stdout.strip())


def test_the_output_that_is_kept_is_bounded_and_a_slow_window_starts_again(ts, tmp_path):
    key = ts.open(tmp_path, "app", command=["/bin/sh", "-c", "yes 0123456789 | head -c 4000000; echo the-end; sleep 30"])
    until(lambda: "the-end" in output(ts, key)[-100:], 30)  # nobody reads, and the program does not wait
    session = ts.get(key)
    assert len(session.data) <= pty_session.KEPT
    part = session.part(10)
    assert part["reset"] and len(part["data"]) <= pty_session.PART


def test_output_that_a_window_got_before_is_marked_old(ts, tmp_path):
    key = ts.open(tmp_path, "app", command=["/bin/sh", "-c", "echo first; sleep 1; echo second; sleep 30"])
    until(lambda: "first" in output(ts, key))
    stream = ts.stream("", quiet=5)
    first = next(stream)
    assert not first["old"] and b"first" in base64.b64decode(first["data"])
    again = next(ts.stream("", quiet=5))  # for example a reload of the page
    assert again["old"] and b"first" in base64.b64decode(again["data"])
    new = next(stream)
    assert not new["old"] and b"second" in base64.b64decode(new["data"])
    assert next(ts.stream(f"{key}:{new['at']}", quiet=0.1)) is None


def events(h, headers):
    """A window on the stream of the terminals. Gives the response and its events."""
    conn = http.client.HTTPConnection(h.url.removeprefix("http://"), timeout=10)
    conn.request("GET", "/api/terminal_stream?at=", headers=headers)
    r = conn.getresponse()
    return r, (json.loads(line[6:]) for line in iter(r.readline, b"") if line.startswith(b"data: "))


def test_a_window_that_closed_does_not_make_new_output_old(h, home):
    """A page drops the keys that come while it writes old output."""
    headers = login(h)
    try:
        key = h.post("terminal_open", {"repo": "app", "cols": 80, "rows": 24})["id"]
        ready(h.terminals, key)
        closed, parts = events(h, headers)
        next(parts)
        closed.close()  # for example a reload of the page
        type_in(h.terminals, key, "echo new-$((1+1))\r")
        until(lambda: "new-2\r" in output(h.terminals, key))
        window, parts = events(h, headers)
        assert not next(p for p in parts if b"new-2\r" in base64.b64decode(p["data"]))["old"]
        window.close()
    finally:
        h.terminals.stop()


# ---------------------------------------------------------------- the routes

ROUTES = [("POST", "/api/terminal_open", {"repo": "app", "cols": 80, "rows": 24}), ("POST", "/api/terminal_input", {"id": "x", "data": "ls\r"}),
          ("POST", "/api/terminal_resize", {"id": "x", "cols": 80, "rows": 24}), ("POST", "/api/terminal_close", {"id": "x"}), ("GET", "/api/terminal_stream", None), ("GET", "/api/start", None)]


def login(h):
    """The headers of a browser that can use a terminal."""
    cookie = h.doors.new_cookie()
    return {"Cookie": f"shipit_home={cookie}", "X-Terminal-Key": h.doors.terminal_key(cookie)}


@pytest.mark.parametrize("method,path,data", ROUTES)
def test_only_the_cookie_of_the_owner_opens_a_route(h, home, method, path, data):
    keys = [h.doors.lead, h.doors.agent, h.doors.key("app:chat-1"), h.doors.key(LEAD)]
    for headers in [{}, {"Cookie": "shipit_home=wrong"}, *({"Authorization": f"Bearer {k}"} for k in keys)]:
        assert call(h, method, path, data, **headers)[0] == 403, headers
    assert h.terminals.list() == []


@pytest.mark.parametrize("method,path,data", ROUTES[:-1])
def test_a_wrong_host_or_origin_is_refused(h, home, method, path, data):
    owner = login(h)
    for headers in ({"Host": "evil.example"}, {"Origin": "http://evil.example"}, {"Origin": "null"}):
        assert call(h, method, path, data, **owner, **headers)[0] == 403, headers
    assert h.terminals.list() == []


@pytest.mark.parametrize("method,path,data", ROUTES[:-1])
def test_the_cookie_alone_opens_no_terminal_route(h, home, method, path, data):
    """A browser sends the cookie to each server on 127.0.0.1, so another server can have it."""
    mine, other = login(h), login(h)
    for headers in ({"Cookie": mine["Cookie"]}, {**mine, "X-Terminal-Key": "wrong"}, {**mine, "X-Terminal-Key": other["X-Terminal-Key"]},
                    {"X-Terminal-Key": mine["X-Terminal-Key"]}):
        assert call(h, method, path, data, **headers)[0] == 403, headers
    assert h.terminals.list() == []


def test_only_the_dialog_of_the_terminal_gives_a_terminal_key(h, home):
    h.allow, asked = lambda: True, []
    h.allow_terminal = lambda code: asked.append(code) and False
    status, body, cookie = call(h, "POST", "/api/knock", {}, Origin=h.url)
    assert status == 200 and "terminals" not in body and not asked
    owner = {"Cookie": cookie.split(";")[0]}
    keys = [h.doors.lead, h.doors.agent, h.doors.key("app:chat-1")]
    for headers in ({}, owner, {**owner, "Origin": "http://evil.example"}, {**owner, "Origin": h.url, "Host": "evil.example"}, *({"Authorization": f"Bearer {k}", "Origin": h.url} for k in keys)):
        assert call(h, "POST", "/api/unlock", {}, **headers)[0] == 403, headers
    assert not asked  # none of them reached the dialog
    for wrong in ("", "12345", '1" & x', "abcd"):
        assert call(h, "POST", "/api/unlock", {"code": wrong}, **owner, Origin=h.url)[0] == 403
    assert not asked  # the code goes into the dialog, so it is 4 digits
    status, body, _ = call(h, "POST", "/api/unlock", {"code": "0042"}, **owner, Origin=h.url)  # "No"
    assert status == 403 and "terminals" not in body and asked == ["0042"]
    h.allow_terminal = lambda code: True
    status, body, _ = call(h, "POST", "/api/unlock", {"code": "0042"}, **owner, Origin=h.url)
    assert status == 200
    assert call(h, "POST", "/api/terminal_close", {"id": "x"}, **owner, **{"X-Terminal-Key": json.loads(body)["terminals"]})[0] == 200


@pytest.mark.parametrize("name", ["allow", "allow_terminal"])
def test_the_dialogs_say_what_the_browser_can_do(h, home, monkeypatch, name):
    asked = []
    monkeypatch.setattr(subprocess, "run", lambda args, **_: asked.append(args[2]) or subprocess.CompletedProcess(args, 1, ""))
    ask = lambda: h.allow() if name == "allow" else h.allow_terminal("0042")  # noqa: E731
    assert not ask()
    words = 'run any command on this Mac. Did you press \\"Terminal\\" now?' if name == "allow_terminal" else "ask to run commands on this Mac"
    assert words in asked[0] and 'default button "No"' in asked[0]
    if name == "allow_terminal":
        assert "shows the code 0042" in asked[0]
        assert not ask() and len(asked) == 1  # no new dialog right after a "No"
        h.refused -= 60
        assert not ask() and len(asked) == 2


def test_a_terminal_key_does_not_work_after_the_app_ends_and_is_in_no_file(h):
    cookie = h.doors.new_cookie()
    key = h.doors.terminal_key(cookie)
    again = server.Doors(h.doors.file)  # the app after its next start
    assert h.doors.opens_terminals(cookie, key) and again.knows(cookie) and not again.opens_terminals(cookie, key)
    assert h.doors.mark(f"{cookie} {key}") not in h.doors.file.read_text()


def test_the_app_proves_itself_to_a_browser_with_the_secret_of_that_browser(h, home):
    h.allow_terminal = lambda code: True
    owner = {"Cookie": f"shipit_home={h.doors.new_cookie()}"}
    peer = json.loads(call(h, "POST", "/api/unlock", {"code": "0042"}, **owner, Origin=h.url)[1])["peer"]
    name, secret = peer.split(":")
    path = f"/api/peer?name={name}&nonce=abc"
    assert call(h, "GET", path)[0] == 403
    again = server.Doors(h.doors.file)  # also after a restart of the app
    proof = hmac.new(secret.encode(), b"abc", hashlib.sha256).hexdigest()
    assert json.loads(call(h, "GET", path, **owner)[1])["proof"] == proof == again.proof(name, "abc")


@pytest.mark.parametrize("who", ["lead", "agent", "chat"])
def test_no_key_reaches_a_terminal_through_the_agent_route(h, home, who):
    key = {"lead": h.doors.lead, "agent": h.doors.agent, "chat": h.doors.key("app:chat-1")}[who]
    for do in ("terminal_open", "terminal_input", "terminal_resize", "terminal_close", "terminal_stream", "terminals"):
        status, body, _ = call(h, "POST", "/agent", {"do": do, "words": []}, Authorization=f"Bearer {key}")
        assert status == 400 and "not known" in body
    assert h.terminals.list() == []


def test_the_xterm_files_have_the_hashes_that_are_written_down():
    rows = re.findall(r"^\| `([^`]+)` \|.*\| `([0-9a-f]{64})` \|$", (WEB / "xterm-files.md").read_text(), re.M)
    assert {n for n, _ in rows} == {p.name for p in WEB.glob("xterm*") if p.name != "xterm-files.md"}
    for name, digest in rows:
        assert hashlib.sha256((WEB / name).read_bytes()).hexdigest() == digest, name


def test_nginx_and_the_app_give_the_same_content_security_policy():
    policy = server.SAFE["Content-Security-Policy"]
    assert f'add_header Content-Security-Policy "{policy}" always;' in (ROOT / "home" / "container" / "nginx.conf").read_text()
    assert "script-src" not in policy and "default-src 'self';" in policy


# ---------------------------------------------------------------- the window, in a real browser


@pytest.fixture
def window(chrome, h, home, terminal_dialog):
    context = chrome.new_context(viewport={"width": 1400, "height": 900})
    context.grant_permissions(["clipboard-read", "clipboard-write"])
    page = context.new_page()
    x = Window(page)
    x.h, x.asked = h, terminal_dialog.asked
    page.goto(h.enter())
    with page.expect_response("**/api/terminal_resize"):  # the page sends it after it drew the first output
        page.get_by_role("button", name="Terminal", exact=True).click()
    x.key = until(lambda: h.terminals.list())[0]["id"]
    ready(h.terminals, x.key)
    until(lambda: re.search("[%$]", screen(x)))  # the stream of the page is open, so no first request of it comes late
    assert x.asked == [1]  # one question, and no second click
    yield x
    context.close()
    h.terminals.stop()


def screen(x):
    return x.page.locator("#dock .screen:visible .xterm-rows").inner_text().replace("\xa0", " ")


def run(x, command, result):
    x.page.keyboard.type(command)
    x.page.keyboard.press("Enter")
    until(lambda: result in screen(x))


def size(x):
    s = x.h.terminals.get(x.key)
    rows, cols = struct.unpack("HHHH", fcntl.ioctl(s.master, termios.TIOCGWINSZ, bytes(8)))[:2]
    return cols, rows


def test_the_owner_types_and_sees_colors_and_keys_work(window, tmp_path):
    x, p = window, window.page
    run(x, "printf '\\033[31mred\\033[0m\\n'; echo sum-$((2+3))", "sum-5")
    colors = p.locator("#dock .xterm-rows span", has_text="red").last.evaluate("e => getComputedStyle(e).color")
    plain = p.locator("#dock .xterm-rows span", has_text="sum-5").last.evaluate("e => getComputedStyle(e).color")
    assert colors != plain
    run(x, "echo arrows-$((1+1))", "arrows-2")
    p.keyboard.press("ArrowUp")
    p.keyboard.press("Enter")
    until(lambda: screen(x).count("arrows-2") >= 2)
    p.keyboard.type("sleep 60")
    p.keyboard.press("Enter")
    until(x.h.terminals.running)
    p.keyboard.press("Control+c")
    until(lambda: not x.h.terminals.running())
    p.locator("#rail").get_by_role("button", name="Login page").first.click()  # an open item: Escape closes it, but not from the terminal
    p.locator("#dock .screen:visible").click()
    p.keyboard.type("cat -v")
    p.keyboard.press("Enter")
    until(x.h.terminals.running)
    p.keyboard.press("Escape")
    p.keyboard.press("Enter")
    until(lambda: "^[" in screen(x))
    assert p.locator("#pane").is_visible()
    p.keyboard.press("Control+d")
    until(lambda: not x.h.terminals.running())
    run(x, "seq 1 500 | less", ":")
    p.keyboard.press("G")
    until(lambda: "500" in screen(x) and "(END)" in screen(x))
    p.keyboard.press("q")
    until(lambda: not x.h.terminals.running())
    assert not x.errors, x.errors


# The keys that copy and paste in a browser: a Mac and Linux differ.
COPY, PASTE = ("Meta+c", "Meta+v") if sys.platform == "darwin" else ("Control+Insert", "Shift+Insert")


def test_copy_and_paste_and_a_large_paste(window, tmp_path):
    x, p = window, window.page
    run(x, "echo copy-this-word", "copy-this-word")
    row = p.locator("#dock .xterm-rows > div", has_text=re.compile("^copy-this-word")).first.bounding_box()
    p.mouse.dblclick(row["x"] + 20, row["y"] + row["height"] / 2)
    p.keyboard.press(COPY)
    until(lambda: "copy" in p.evaluate("navigator.clipboard.readText()"))
    text = "".join(f"line {n} äöü€\n" for n in range(20000))  # more than one request can hold
    out = tmp_path / "pasted"
    run(x, f"stty -echo; cat > {out}; echo cat-$((3+3))", "cat >")
    until(x.h.terminals.running)
    p.evaluate("t => navigator.clipboard.writeText(t)", text)
    p.keyboard.press(PASTE)
    until(lambda: out.exists() and out.stat().st_size >= len(text.encode()), 30)
    p.keyboard.press("Control+d")
    until(lambda: "cat-6" in screen(x))
    assert out.read_text() == text


def drag(p, at, to, drop=True):
    p.mouse.move(*at)
    p.mouse.down()
    p.mouse.move(*to, steps=5)
    if drop:
        p.mouse.up()


def middle(locator):
    box = locator.bounding_box()
    return box["x"] + box["width"] / 2, box["y"] + box["height"] / 2


def place(p, selector):
    return p.locator(selector).evaluate("e => e.parentElement.id")


def settled(x):
    """Wait until the shell has the rows of the terminal on the page: a drag sends a size for more than one of its steps."""
    x.page.evaluate("new Promise(done => requestAnimationFrame(() => requestAnimationFrame(done)))")  # the page saw the last step
    until(lambda: size(x)[1] == x.page.locator("#dock .screen:visible .xterm-rows > div").count())


def test_the_borders_change_the_size_of_the_terminal(window):
    x, p = window, window.page
    until(lambda: size(x) != (80, 24))
    cols, rows = size(x)
    at = p.get_by_role("separator", name="Width of the right column").bounding_box()
    drag(p, (at["x"] + 4, 300), (at["x"] - 200, 300))
    until(lambda: size(x)[0] > cols + 15)
    p.get_by_role("button", name="Move to the bottom").click()
    until(lambda: size(x)[1] < rows)
    cols, rows = size(x)
    at = p.get_by_role("separator", name="Height of the bottom panes").bounding_box()
    drag(p, (at["x"] + 100, at["y"] + 4), (at["x"] + 100, at["y"] - 150))
    until(lambda: size(x)[1] > rows + 5)
    settled(x)
    p.locator("#dock .screen:visible").click()
    run(x, "stty size", f"{size(x)[1]} {size(x)[0]}")
    wanted = size(x)
    p.reload()
    until(lambda: p.locator("#bottom #dock .screen").is_visible())
    time.sleep(0.5)
    assert size(x) == wanted and not x.errors, x.errors


def test_an_older_size_does_not_replace_a_newer_one(window):
    x, p, held = window, window.page, []

    def rows():
        return p.locator("#dock .screen:visible .xterm-rows > div").count()

    def final():
        p.wait_for_timeout(20)  # the wait lets Playwright call the route
        for route in [held.pop() for _ in range(len(held))]:  # the newest first: the network can do this
            route.fulfill(response=route.fetch())
        return size(x)[1] == rows()

    p.route("**/api/terminal_resize", held.append)
    before = rows()
    p.set_viewport_size({"width": 1400, "height": 750})
    until(lambda: p.wait_for_timeout(20) or held)
    first = rows()
    assert first < before
    p.set_viewport_size({"width": 1400, "height": 600})
    until(lambda: rows() < first)
    p.wait_for_timeout(200)  # time for a second request to leave the page before the answer to the first
    until(final)
    assert not x.errors, x.errors


def test_the_button_opens_a_shell_in_the_folder_of_what_is_open(window, tmp_path):
    x, p = window, window.page

    def folder(name):
        run(x, f"pwd > {tmp_path / name}; echo wrote-$((1+1))", "wrote-2")
        return (tmp_path / name).read_text().strip()

    assert x.h.terminals.get(x.key).repo == x.h.root.name
    assert folder("first") == str(x.h.root.resolve())
    p.locator("#rail").get_by_role("button", name="Login page").first.click()
    p.locator("#pane .card").wait_for()
    p.get_by_role("button", name="Terminal", exact=True).click()
    until(lambda: len(x.h.terminals.list()) == 2)
    second = x.h.terminals.list()[1]["id"]
    ready(x.h.terminals, second)
    until(lambda: p.locator("#dock .screen:visible textarea").evaluate("e => e === document.activeElement"))  # the cursor is in it
    assert folder("second") == str(x.h.repos["app"].folder)


def test_the_place_follows_what_is_open_until_the_owner_moves_the_pane(window):
    x, p = window, window.page
    assert place(p, "#dock") == "right"
    assert p.locator("#dock").bounding_box()["x"] > p.locator("#lead").bounding_box()["x"]
    run(x, "sleep 60 & echo started-$((1+1))", "started-2")
    p.locator("#rail").get_by_role("button", name="Login page").first.click()
    until(lambda: place(p, "#dock") == "bottom")
    assert p.locator("#dock").is_visible() and x.h.terminals.running()
    for chat in ("#lead", "#pane"):  # nothing between the messages and the message box
        assert p.locator(chat).evaluate("e => e.querySelector('.log').nextElementSibling.className") == "write"
    head = p.locator("#dock .head h2")
    drag(p, middle(head), (1380, 300), drop=False)
    assert p.locator("#drop").is_visible() and p.locator("#drop").inner_text() == "Right"
    p.keyboard.press("Escape")
    p.mouse.up()
    assert place(p, "#dock") == "bottom" and p.locator("#pane").is_visible() and not p.locator("#drop").is_visible()
    drag(p, middle(head), (1380, 300))
    assert place(p, "#dock") == "right"
    assert p.locator("#dock").bounding_box()["x"] >= p.locator("#pane").bounding_box()["x"] + p.locator("#pane").bounding_box()["width"] - 2
    assert p.evaluate("document.documentElement.scrollWidth") <= 1400
    p.reload()
    until(lambda: p.locator("#right #dock").is_visible())
    drag(p, middle(head), (700, 880))
    p.locator("#rail").get_by_role("button", name="Login page").first.click()
    p.locator("#pane").get_by_role("button", name="Close").click()
    assert place(p, "#dock") == "bottom"  # the place of the owner wins
    drag(p, middle(head), (500, 300))  # not near an edge
    assert place(p, "#dock") == "bottom" and not x.errors, x.errors


def test_terminal_is_the_last_button_of_the_lead_bar_and_clear_context_looks_like_compact(window):
    x, p = window, window.page
    bar = p.locator("#lead .head")
    button = lambda name: bar.get_by_role("button", name=name, exact=True)
    names = ["Compact", "Clear context", "Terminal"]
    assert bar.locator("button").all_inner_texts() == names
    p.mouse.move(700, 500)  # no button has the look of the pointer on it
    looks = [button(n).evaluate("e => [e.className, getComputedStyle(e).backgroundColor, getComputedStyle(e).borderColor]") for n in names]
    assert looks[0][0] == "btn small" and looks[1:] == looks[:1] * 2, looks
    rail = p.locator("#rail")
    assert rail.get_by_role("button", name="Terminal", exact=True).count() == 0 and rail.locator(".new-term").count() == 0  # no empty space
    p.locator("#dock").get_by_role("button", name="Hide").click()
    rail.get_by_role("button", name="Show terminals (1)").click()
    until(lambda: p.locator("#dock").is_visible() and rail.locator(".new-term").count() == 0)
    rail.get_by_role("button", name="Login page").first.click()  # an item
    p.locator("#pane .card").wait_for()
    assert p.get_by_role("button", name="Agent commands").count() == 0
    rail.get_by_role("button", name="Chat", exact=True).first.click()  # a chat of a repo
    p.locator("#pane .head").get_by_role("button", name="End chat").wait_for()
    assert p.get_by_role("button", name="Agent commands").count() == 0
    x.h.post("send", {"chat": LEAD, "text": "forget me"})
    until(lambda: "You said:" in p.locator("#lead .log").inner_text() and not x.h.chats.list()[0]["busy"])
    button("Clear context").click()
    button("Yes, clear it").click()
    p.locator("#lead .log .hello").wait_for()
    assert not x.h.chats.entries(LEAD) and not x.errors, x.errors


@pytest.mark.parametrize("width,height", [(760, 700), (360, 640)])
def test_a_narrow_lead_bar_wraps_and_terminal_can_be_pressed(window, width, height):
    x, p = window, window.page
    p.set_viewport_size({"width": width, "height": height})
    until(lambda: place(p, "#dock") == "bottom")
    bar = p.locator("#lead .head")
    assert bar.evaluate("head => [...head.querySelectorAll('button, select')].every(e => e.getBoundingClientRect().right <= head.getBoundingClientRect().right + 0.5) && head.scrollWidth <= head.clientWidth")
    bar.get_by_role("button", name="Terminal", exact=True).click()
    until(lambda: len(x.h.terminals.list()) == 2)
    assert p.evaluate("document.documentElement.scrollWidth") <= width and not x.errors, x.errors


@pytest.mark.parametrize("width,height", [(900, 700), (360, 640)])
def test_a_small_window_has_the_pane_at_the_bottom_with_no_drag(window, width, height):
    x, p = window, window.page
    p.set_viewport_size({"width": width, "height": height})
    until(lambda: place(p, "#dock") == "bottom")
    assert p.locator("#tabs" if width <= 720 else "#lead .head").get_by_role("button", name="Terminal", exact=True).is_visible()
    assert not p.locator("#dock .turn").is_visible()
    drag(p, middle(p.locator("#dock .head h2")), (width - 5, 100), drop=False)
    assert not p.locator("#drop").is_visible()
    p.mouse.up()
    p.locator("#tabs").get_by_role("button", name="Work").click() if width <= 720 else None
    p.locator("#rail").get_by_role("button", name="Login page").first.click()
    p.locator("#pane .card").wait_for()
    boxes = p.locator("#pane > *").evaluate_all("all => all.filter(e => e.getClientRects().length && e.role !== 'separator').map(e => [e.getBoundingClientRect().top, e.getBoundingClientRect().bottom, e.scrollHeight - e.clientHeight])")
    assert all(above[1] <= below[0] + 1 for above, below in zip(boxes, boxes[1:])), boxes  # no part covers another one
    assert width > 720 or boxes[1][2] <= 1, boxes  # the facts and buttons of the item are not cut
    assert p.evaluate("document.documentElement.scrollWidth") <= width and not x.errors, x.errors


def test_a_reload_shows_the_terminal_again_and_answers_no_old_query(window, tmp_path):
    x, p = window, window.page
    # A program that asks the terminal what it is, and keeps each byte that comes back.
    program = tmp_path / "ask.py"
    program.write_text(f"""import os, tty, select
tty.setraw(0)
os.write(1, b"\\x1b[c\\x1b[6n asked\\r\\n")
with open({str(tmp_path / 'answers')!r}, "ab", buffering=0) as f:
    while select.select([0], [], [], 8)[0]:
        f.write(os.read(0, 100))
""")
    run(x, f"{sys.executable} {program}", "asked")
    answers = tmp_path / "answers"
    until(lambda: answers.exists() and b"c" in answers.read_bytes())
    time.sleep(0.5)
    before = answers.read_bytes()
    p.reload()  # the panel opens again by itself
    until(lambda: "asked" in screen(x))
    time.sleep(1)
    assert answers.read_bytes() == before and x.h.terminals.running()
    p.close()
    assert x.h.terminals.running()  # a closed window stops no program


def test_a_reload_keeps_the_screen_of_a_terminal_that_is_not_selected(window):
    x, p = window, window.page
    p.get_by_role("button", name="Move to the bottom").click()
    until(lambda: size(x)[0] > 120)
    p.locator("#dock .screen:visible").click()
    run(x, "for i in $(seq 100 160); do printf '%s %0110d END\\n' $i 0; done | less", "100 000")
    until(lambda: screen(x).rstrip().endswith(":"))  # the prompt of less. The prompt of bash has a ":" too
    before = screen(x)
    p.get_by_role("button", name="Terminal", exact=True).click()
    until(lambda: len(x.h.terminals.list()) == 2)
    p.reload()
    pick = p.get_by_role("combobox", name="Open terminals")
    until(lambda: pick.is_visible() and pick.input_value() == x.h.terminals.list()[1]["id"])
    time.sleep(1)  # the output of both is there
    pick.select_option(x.key)
    until(lambda: screen(x) == before)


def test_a_browser_from_before_the_terminals_asks_the_owner_again(window):
    x, p = window, window.page
    p.evaluate("localStorage.removeItem('terminals-key')")
    x.asked.clear()
    p.reload()
    p.get_by_role("button", name="Show terminals (1)").click()
    until(lambda: re.search("[%$]", screen(x)))  # a click before xterm.js draws takes the focus away from it
    p.locator("#dock .screen:visible").click()
    run(x, "echo back-$((4+4))", "back-8")
    assert x.asked == [1] and not x.errors, x.errors


def test_after_a_new_start_of_the_app_the_next_terminal_asks_the_owner_again(window):
    x, p = window, window.page
    old = p.evaluate("localStorage.getItem('terminals-key')")
    x.h.doors.terminals.clear()  # as a new start of the app
    x.asked.clear()
    p.get_by_role("button", name="Terminal", exact=True).click()
    until(lambda: len(x.h.terminals.list()) == 2)
    assert x.asked == [1] and p.evaluate("localStorage.getItem('terminals-key')") != old


def test_more_than_one_terminal_and_close(window, tmp_path):
    x, p = window, window.page
    run(x, "echo in-the-first", "in-the-first")
    p.get_by_role("button", name="Terminal", exact=True).click()
    until(lambda: len(x.h.terminals.list()) == 2)
    pick = p.get_by_role("combobox", name="Open terminals")
    until(lambda: pick.input_value() == x.h.terminals.list()[1]["id"])
    pick.select_option(x.key)
    until(lambda: "in-the-first" in screen(x))
    p.get_by_role("button", name="Close terminal").click()
    assert len(x.h.terminals.list()) == 2  # one press only asks
    p.get_by_role("button", name="Yes, end its programs").click()
    until(lambda: [t["title"] for t in x.h.terminals.list()] == [f"{x.h.root.name} 2"])
    p.get_by_role("button", name="Hide").click()
    assert not p.locator("#dock").is_visible() and len(x.h.terminals.list()) == 1
    assert p.locator("#lead").get_by_role("button", name="Terminal", exact=True).is_visible()
    p.get_by_role("button", name="Show terminals (1)").click()
    assert p.locator("#dock").is_visible()
    assert not x.errors, x.errors


def test_a_window_with_nothing_gets_the_size_also_with_no_output(ts, tmp_path):
    key = ts.open(tmp_path, "app", 61, 17, command=["/bin/sleep", "30"])
    first = next(ts.stream("", quiet=5))
    assert (first["cols"], first["rows"], first["end"], first["data"]) == (61, 17, 0, "")
    assert next(ts.stream(f"{key}:0", quiet=0.1)) is None


def test_the_modes_of_dropped_output_come_before_the_kept_output(ts, tmp_path, monkeypatch):
    monkeypatch.setattr(pty_session, "KEPT", 1000)
    text = r"printf '\033[?2004h\033[?1049h\033[?1;1006h\033=\033[?25l\033[?25h'; yes 0123456789 | head -c 5000; echo the-end; sleep 30"
    key = ts.open(tmp_path, "app", command=["/bin/sh", "-c", text])
    until(lambda: "the-end" in output(ts, key))
    data = ts.get(key).part(None)["data"]
    for mode in (b"2004h", b"1049h", b"1h", b"1006h", b"66h", b"25h"):
        assert b"\x1b[?" + mode in data
    assert b"25l" not in data


def test_a_cut_does_not_split_a_mode_and_a_reset_ends_all():
    data = b"abc\x1b[?2004h"
    assert [pty_modes.whole(data, cut) for cut in (3, 4, 8, len(data))] == [3, 3, 3, len(data)]
    modes = {}
    pty_modes.note(modes, b"\x1b[?2004h\x1bc\x1b[?1h\x1b[?2026h")
    assert modes == {1: True}


def test_no_in_the_dialog_asks_one_time(window, terminal_dialog):
    x, p = window, window.page
    terminal_dialog.allowed = False
    p.evaluate("localStorage.removeItem('terminals-key')")
    p.locator("#lead .head").get_by_role("button", name="Terminal").click()
    until(lambda: "You did not allow it." in p.locator("#toast").inner_text())
    time.sleep(0.3)
    assert len(x.asked) == 2 and len(x.h.terminals.list()) == 1


def test_the_key_does_not_go_to_a_program_that_cannot_prove_it_is_the_app(window):
    p = window.page
    sent = []
    p.route("**/api/peer*", lambda route: route.fulfill(json={"proof": "0" * 64}))
    p.on("request", lambda r: sent.append(r.url) if "x-terminal-key" in r.headers else None)  # only after the false app is there
    p.locator("#dock .screen:visible").click()
    p.keyboard.type("x")
    until(lambda: "The app does not answer" in p.locator("#toast").inner_text())
    assert not sent


def test_a_new_login_file_allows_a_new_terminal_key(window):
    x, p = window, window.page
    old = p.evaluate("localStorage.getItem('terminals-key')")
    x.h.terminals.close(x.key)
    x.h.doors.windows.clear()
    x.h.doors.file.unlink()
    p.goto(x.h.enter())
    sent = []
    p.on("request", lambda r: sent.append(r.headers["x-terminal-key"]) if "x-terminal-key" in r.headers else None)
    p.get_by_role("button", name="Terminal", exact=True).click()
    until(lambda: len(x.h.terminals.list()) == 1)
    assert x.asked == [1, 1]
    assert p.evaluate("localStorage.getItem('terminals-key')") != old
    assert old not in sent


@pytest.mark.parametrize("status", [403, None])
def test_a_failed_peer_request_keeps_the_key(window, status):
    x, p = window, window.page
    before = p.evaluate("[localStorage.getItem('terminals-key'), localStorage.getItem('terminals-peer')]")
    p.route("**/api/peer*", lambda route: route.fulfill(status=status) if status else route.abort())
    p.get_by_role("button", name="Terminal", exact=True).click()
    until(lambda: bool(p.locator("#toast").inner_text()))
    assert p.evaluate("[localStorage.getItem('terminals-key'), localStorage.getItem('terminals-peer')]") == before
    assert x.asked == [1] and len(x.h.terminals.list()) == 1


def test_modes_of_two_programs_replay_in_order_of_last_change():
    modes = {}
    pty_modes.note(modes, b"\x1b[?1002h\x1b[?1000h\x1b[?1000l\x1b[?1002l")
    pty_modes.note(modes, b"\x1b[?1000h\x1b[?1002h\x1b[?1006h")
    assert pty_modes.again(modes) == b"\x1b[?1000h\x1b[?1002h\x1b[?1006h"


def test_old_output_is_drawn_at_its_own_width_after_a_reload(window):
    x, p = window, window.page
    narrow = size(x)[0]
    p.set_viewport_size({"width": 2400, "height": 900})
    until(lambda: size(x)[0] > 90 > narrow)
    run(x, "clear; echo one-$((1+1))", "one-2")
    run(x, "echo two-$((1+1))", "two-2")
    was = size(x)
    p.goto("about:blank")
    p.set_viewport_size({"width": 1900, "height": 900})
    p.goto(x.h.url)
    p.locator("#rail").get_by_role("button", name="Show terminals (1)").or_(p.locator("#dock .screen:visible")).first.wait_for()
    if p.locator("#dock").is_hidden():
        p.locator("#rail").get_by_role("button", name="Show terminals (1)").click()
    until(lambda: "two-2" in screen(x) and size(x) != was)
    time.sleep(0.5)
    assert not [line for line in screen(x).splitlines() if line.strip() == "%"]


def test_a_new_shell_starts_with_the_size_of_its_pane(window):
    x, p = window, window.page
    real, asked = x.h.terminals.open, []
    x.h.terminals.open = lambda folder, repo, cols, rows: asked.append((cols, rows)) or real(folder, repo, cols, rows)
    p.locator("#lead .head").get_by_role("button", name="Terminal").click()
    until(lambda: len(x.h.terminals.list()) == 2)
    x.key = x.h.terminals.list()[1]["id"]
    ready(x.h.terminals, x.key)
    time.sleep(0.5)
    assert asked == [size(x)] != [(80, 24)]


def test_each_part_of_old_output_has_the_size_that_it_was_written_for(ts, tmp_path, monkeypatch):
    key = ts.open(tmp_path, "app", 100, 30, command=["/bin/sh", "-c", "echo wide; read x; echo narrow; sleep 30"])
    session = ts.get(key)
    until(lambda: "wide" in output(ts, key))
    session.resize(90, 20)
    session.resize(60, 20)  # no output between the two: the first one counts for nothing
    type_in(ts, key, "\r")
    until(lambda: "narrow" in output(ts, key))
    session.resize(70, 20)  # no output after it
    first = session.part(None)
    second = session.part(first["at"])
    assert (first["cols"], first["rows"], first["data"]) == (100, 30, b"wide\r\n")
    assert (second["cols"], second["rows"]) == (60, 20) and b"narrow" in second["data"]
    assert session.part(second["at"]) is None
    assert (session.part(None)["cols"], session.part(second["at"] - 1)["cols"]) == (100, 60)
    monkeypatch.setattr(pty_session, "KEPT", 4)
    session.keep(b"\nend")
    assert session.part(None)["cols"] == 70 and len(session.sizes) == 1  # the sizes of dropped output are gone


def test_earlier_output_has_no_prompt_marks_after_a_narrower_pane_and_a_reload(window):
    x, p = window, window.page
    p.set_viewport_size({"width": 2400, "height": 900})
    until(lambda: size(x)[0] > 110)
    wide = size(x)[0]
    run(x, "clear; echo one-$((1+1))", "one-2")
    run(x, "echo two-$((1+1))", "two-2")
    p.set_viewport_size({"width": 1400, "height": 900})
    until(lambda: size(x)[0] < wide - 20)
    run(x, "echo three-$((1+2))", "three-3")
    p.reload()
    until(lambda: "three-3" in screen(x))
    time.sleep(0.5)
    shown = screen(x)
    assert "one-2" in shown and "two-2" in shown
    assert not [line for line in shown.splitlines() if line.strip() == "%"], shown


def test_one_turn_of_the_stream_sends_the_parts_of_many_sizes_up_to_a_limit(ts, tmp_path, monkeypatch):
    key = ts.open(tmp_path, "app", command=["/bin/sleep", "30"])
    session = ts.get(key)
    for n in range(300):  # a long drag: each size has a little output
        session.keep(b"0123456789")
        session.resize(80 + n % 2, 24)
    events = ts.news({})
    assert len(events) == 299 and events[-1]["at"] == events[-1]["end"] == 3000
    monkeypatch.setattr(terminals, "PART", 1000)
    assert len(ts.news({})) == 99


def test_output_from_a_wider_pane_has_no_prompt_marks_after_hide_and_show(window):
    x, p = window, window.page
    p.set_viewport_size({"width": 2400, "height": 900})
    until(lambda: size(x)[0] > 110)
    wide = size(x)[0]
    run(x, "clear; echo one-$((1+1))", "one-2")
    run(x, "sleep 2; echo two-$((1+1))", "sleep 2")
    p.get_by_role("button", name="Hide").click()
    p.set_viewport_size({"width": 1400, "height": 900})
    until(lambda: "two-2" in output(x.h.terminals, x.key))
    p.locator("#rail").get_by_role("button", name="Show terminals (1)").click()
    until(lambda: "two-2" in screen(x) and size(x)[0] < wide - 20)
    time.sleep(0.5)
    shown = screen(x)
    assert not [line for line in shown.splitlines() if line.strip() == "%"], shown


def test_a_very_long_mode_number_is_ignored():
    modes = {}
    pty_modes.note(modes, b"\x1b[?" + b"9" * 5000 + b"h\x1b[?12345;2004h")
    assert modes == {2004: True}
