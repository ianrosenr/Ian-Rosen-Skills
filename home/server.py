"""The local web server of the app: the window of the owner, and the commands of the lead agent (act.py).

Only this Mac can reach it (127.0.0.1). It also serves the files of the page (web/), with no login. A browser gets in with a code that works one time, or when the owner allows it in a dialog of the Mac.
Then it has a cookie for one year. The app keeps only a hash of the cookie, so an agent that reads the file cannot get in.
The keys of the agents open only `/agent`: they cannot merge. Each chat gets its own key, which names the chat: a chat starts only its own build.
The lead agent gets the key `lead`, which can also write in another chat. The key `agent` names no chat, so it starts no build. It is in running.json.
The key `lead`, the keys of the chats and their secret are in no file.
A terminal of the window (terminals.py) needs the cookie and also the terminal key of that login: no key of an agent reaches it.
A browser sends the cookie to each server on 127.0.0.1, whatever its port. So the terminal key is not a cookie: only the page of the app has it,
in its storage, and sends it in a header. The app keeps terminal keys only in memory. While the app is down, another program can serve a page on its
address and read that storage: each key there is then from an app that ended, and opens nothing. A browser with the cookie gets it from /api/unlock, after the owner allows it in a second dialog of the Mac.
Before the page sends the key, the app proves with /api/peer that it is the app: another program can listen on its port while it is down.
"""

import base64
import hashlib
import hmac
import json
import queue
import re
import secrets
import select
import socket
import threading
from http.cookies import SimpleCookie
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

import page
from chats import LEAD

WEB = Path(__file__).resolve().parent / "web"
TYPES = {".html": "text/html", ".css": "text/css", ".js": "text/javascript", ".svg": "image/svg+xml"}
SAFE = {"Content-Security-Policy": "default-src 'self'; style-src-elem 'self' 'unsafe-inline'; img-src 'self' data:; frame-ancestors 'none'; base-uri 'none'; form-action 'none'",
        "X-Content-Type-Options": "nosniff", "Referrer-Policy": "no-referrer", "Cache-Control": "no-store"}
COOKIE = "shipit_home"
YEAR = 365 * 24 * 3600
PROOF = "proof:"  # this entry in the file of the logins is not a hash: the secret of the proofs
TERMINAL_KEY = "X-Terminal-Key"
LOCKED = "This browser cannot open a terminal yet."
LIMIT = 1_000_000  # bytes of one request
SEND_LIMIT = 28_000_000  # a message with images: 20 MB of images (pictures.py) as base64, and its text. nginx.conf has the same limit
IDLE = 60  # seconds. A client that sends nothing of its request, or reads nothing of the answer, loses its connection after this time


class Windows:
    """The open windows. Each one gets each event."""

    def __init__(self):
        self.queues, self.lock = [], threading.Lock()

    def add(self):
        q = queue.Queue(2000)
        with self.lock:
            self.queues.append(q)
        return q

    def remove(self, q):
        with self.lock:
            if q in self.queues:
                self.queues.remove(q)

    def tell(self, event):
        with self.lock:
            for q in list(self.queues):
                try:
                    q.put_nowait(event)
                except queue.Full:  # a window that sleeps. It connects again and gets all of it
                    self.queues.remove(q)
                    while not q.empty():
                        q.get_nowait()
                    q.put_nowait(None)


class Doors:
    """Who can get in. file: the hashes of the cookies, and the secret of the proofs (peer()). The hashes of the terminal keys are only in memory."""

    def __init__(self, file):
        self.file, self.agent, self.lead, self.codes, self.lock = Path(file), secrets.token_urlsafe(32), secrets.token_urlsafe(32), set(), threading.Lock()
        self.secret = secrets.token_bytes(32)  # for the keys of the chats
        self.terminals = set()  # never in a file: a stored key must not work after the app ended
        try:
            self.windows = set(json.loads(self.file.read_text()))
        except (OSError, ValueError):
            self.windows = set()

    def key(self, chat):
        """The key of one chat."""
        return f"{base64.urlsafe_b64encode(chat.encode()).decode()}.{hmac.new(self.secret, chat.encode(), hashlib.sha256).hexdigest()}"

    def caller(self, key):
        """The id of the chat of this key, "" for the shared key, or None for a wrong key."""
        same = lambda other: secrets.compare_digest(key.encode(), other.encode())  # noqa: E731
        if same(self.lead):
            return LEAD
        if same(self.agent):
            return ""
        try:
            chat = base64.urlsafe_b64decode(key.partition(".")[0]).decode()
        except ValueError:
            return None
        return chat if same(self.key(chat)) else None

    @staticmethod
    def mark(cookie):
        return hashlib.sha256(cookie.encode()).hexdigest()

    def new_cookie(self):
        cookie = secrets.token_urlsafe(32)
        self.keep(cookie)
        return cookie

    def keep(self, login):
        with self.lock:
            self.windows.add(self.mark(login))
            self.write()

    def write(self):
        self.file.touch(mode=0o600)
        self.file.write_text(json.dumps(sorted(self.windows)))

    def terminal_key(self, cookie):
        """A new key that opens the terminals, only together with this cookie."""
        key = secrets.token_urlsafe(32)
        self.terminals.add(self.mark(f"{cookie} {key}"))
        return key

    def peer(self, name):
        """The secret of one browser, with which the app proves to it that it is the app. It opens nothing."""
        with self.lock:
            secret = next((x for x in self.windows if x.startswith(PROOF)), None)
            if not secret:
                secret = PROOF + secrets.token_hex(32)
                self.windows.add(secret)  # in the file with the logins
                self.write()
        return hmac.new(secret.encode(), name.encode(), hashlib.sha256).hexdigest()

    def proof(self, name, nonce):
        return hmac.new(self.peer(name).encode(), nonce.encode(), hashlib.sha256).hexdigest()

    def opens_terminals(self, cookie, key):
        return self.mark(f"{cookie} {key}") in self.terminals

    def knows(self, cookie):
        return self.mark(cookie) in self.windows

    def code(self):
        code = secrets.token_urlsafe(32)
        with self.lock:
            self.codes.add(code)
        return code

    def enter(self, code):
        """The cookie for a code that was not used, or None."""
        with self.lock:
            if code not in self.codes:
                return None
            self.codes.remove(code)
        return self.new_cookie()


def cookie_line(cookie):
    return f"{COOKIE}={cookie}; HttpOnly; SameSite=Strict; Path=/; Max-Age={YEAR}"


def make_server(home, port=0):
    """home: the object that does the work (home.py). It has `windows`, `doors`, `terminals`, `page` (the address of the window), allow() and allow_terminal(code) (each asks the owner), get(path, query), image(query), post(path, data) and agent(do, words, caller)."""

    class Handler(BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"
        timeout = IDLE  # an event stream reads nothing from its window, so this does not cut it

        def handle_one_request(self):
            """All headers of a request get IDLE seconds together, as in nginx: `timeout` starts again at each byte."""
            try:
                self.rfile.peek(1)  # the wait for a request is not part of the time of its headers
            except OSError:
                self.close_connection = True
                return
            self.late = threading.Event()
            self.timer = threading.Timer(IDLE, self.cut)
            self.timer.start()
            try:
                super().handle_one_request()
            finally:
                self.timer.cancel()

        def cut(self):
            """End the read of headers that take too long."""
            self.late.set()
            try:
                self.connection.shutdown(socket.SHUT_RD)
            except OSError:
                pass  # closed already

        def parse_request(self):
            """Refuse a request whose end is not clear: the rest of it can count as the next request."""
            clear = super().parse_request()
            self.timer.cancel()
            self.timer.join()  # it cannot cut the answer now
            if self.late.is_set():  # the headers that came are not all of them
                self.close_connection = True
                return False
            if not clear:
                return False
            sizes = self.headers.get_all("Content-Length", ["0"])
            if "Transfer-Encoding" in self.headers or len(sizes) != 1 or not re.fullmatch("[0-9]{1,12}", sizes[0].strip()):
                self.reply(400, {"error": "wrong request"}, Connection="close")
                return False
            self.size = int(sizes[0])
            return True

        def log_message(self, *_):
            pass

        def reply(self, code, body, kind="application/json", **headers):
            data = body if isinstance(body, bytes) else json.dumps(body).encode()
            try:
                self.send_response(code)
                for name, value in {**SAFE, "Content-Type": f"{kind}; charset=utf-8", "Content-Length": str(len(data)), **{k.replace("_", "-"): v for k, v in headers.items()}}.items():
                    self.send_header(name, value)
                self.end_headers()
                rest = memoryview(data)
                while rest:  # each send() has its own time limit. sendall() has one for all of it, so it cuts a slow reader
                    rest = rest[self.connection.send(rest):]
            except OSError:  # the window closed, or reads nothing. No second answer must go into this one
                self.close_connection = True

        def here(self):
            """False for a page of another site: its name can point to this Mac (DNS rebinding), or it can send a form."""
            host = self.headers.get("Host")
            return host in (f"127.0.0.1:{self.server.server_port}", urlsplit(page.URL).netloc) and self.headers.get("Origin") in (None, f"http://{host}")

        def cookie(self):
            found = SimpleCookie(self.headers.get("Cookie", "")).get(COOKIE)
            return found.value if found else ""

        def owner(self):
            cookie = self.cookie()
            return bool(cookie) and home.doors.knows(cookie)

        def shell(self):
            """True when this browser can use a terminal."""
            return self.owner() and home.doors.opens_terminals(self.cookie(), self.headers.get(TERMINAL_KEY, ""))

        def do_GET(self):
            url = urlsplit(self.path)
            query = {k: v[0] for k, v in parse_qs(url.query).items()}
            if self.size:  # nothing reads the body of a GET, so it must not count as the next request
                self.close_connection = True
            if not self.here():
                port = self.server.server_port
                if self.headers.get("Host") == f"localhost:{port}" and self.path.startswith("/"):  # one address, so one login
                    return self.reply(302, b"", "text/plain", Location=f"http://127.0.0.1:{port}{self.path}")
                return self.reply(403, {"error": "wrong address"})
            if url.path == "/healthz":
                return self.reply(200, b"ok", "text/plain")
            if url.path == "/enter":
                cookie = home.doors.enter(query.get("code", ""))
                if not cookie:
                    return self.reply(403, b"This link was used before. Run `irs home` again.", "text/plain")
                return self.reply(303, b"", "text/plain", Location="/", Set_Cookie=cookie_line(cookie))
            if url.path != "/events" and not url.path.startswith("/api/"):  # no login: a new browser needs the page to ask for one
                return self.page_file(url.path)
            if not self.owner():
                return self.reply(403, b"This browser is not logged in.", "text/plain")
            if url.path == "/events":
                return self.events()
            if url.path == "/api/terminal_stream":
                if not self.shell():
                    return self.reply(403, {"error": LOCKED})
                return self.terminal_stream(query)
            if url.path == "/api/peer":  # before the page sends its terminal key
                return self.reply(200, {"proof": home.doors.proof(query.get("name", ""), query.get("nonce", ""))})
            if url.path == "/api/image":
                return self.image(query)
            self.answer(lambda: home.get(url.path[5:], query))

        def page_file(self, path):
            file = WEB / (path.lstrip("/") or "index.html")
            if file.parent != WEB or file.suffix not in TYPES or not file.is_file():
                return self.reply(404, {"error": "not found"})
            self.reply(200, file.read_bytes(), TYPES[file.suffix])

        def do_POST(self):
            if not self.here() or self.headers.get("Content-Type") != "application/json":
                return self.reply(403, {"error": "wrong address"}, Connection="close")
            if self.size > (SEND_LIMIT if self.path == "/api/send" and self.owner() else LIMIT):  # only the owner can send much
                return self.reply(413, {"error": "The message is too large"}, Connection="close")
            try:
                body = self.rfile.read(self.size)
            except TimeoutError:
                self.close_connection = True
                return
            try:
                data = json.loads(body or b"{}")
            except ValueError:
                return self.reply(400, {"error": "no JSON"})
            if self.path == "/agent":
                scheme, _, key = self.headers.get("Authorization", "").partition(" ")
                caller = home.doors.caller(key) if scheme == "Bearer" else None
                if caller is None:
                    return self.reply(403, {"error": "wrong key"})
                return self.answer(lambda: {"said": home.agent(data["do"], data["words"], caller)})
            if self.path == "/api/knock":  # a browser with no cookie. Origin is there in each POST of a browser
                if self.headers.get("Origin") and home.allow():
                    return self.reply(200, {}, Set_Cookie=cookie_line(home.doors.new_cookie()))
                return self.reply(403, {"error": "You did not allow it."})
            if not self.owner() or not self.path.startswith("/api/"):
                return self.reply(403, {"error": "This browser is not logged in."})
            if self.path == "/api/unlock":  # the first "Terminal" of this browser
                code = str(data.get("code", ""))
                if self.headers.get("Origin") and re.fullmatch("[0-9]{4}", code) and home.allow_terminal(code):  # the code goes into the dialog
                    name = secrets.token_hex(8)
                    peer = f"{name}:{home.doors.peer(name)}"
                    return self.reply(200, {"terminals": home.doors.terminal_key(self.cookie()), "peer": peer})
                return self.reply(403, {"error": "You did not allow it."})
            if self.path.startswith("/api/terminal_") and not self.shell():
                return self.reply(403, {"error": LOCKED})
            self.answer(lambda: home.post(self.path[5:], data) or {})

        def image(self, query):
            try:
                self.reply(200, *home.image(query))
            except (KeyError, ValueError, OSError):
                self.reply(404, {"error": "not found"})

        def answer(self, work):
            try:
                self.reply(200, work())
            except (BrokenPipeError, ConnectionResetError):
                pass
            except KeyError as e:
                self.reply(400, {"error": f"not known: {e}"})
            except Exception as e:  # a ValueError has a text for the owner
                self.reply(400, {"error": str(e) or type(e).__name__})

        def stream_head(self):
            """The start of server-sent events."""
            self.close_connection = True
            self.send_response(200)
            for name, value in {**SAFE, "Content-Type": "text/event-stream", "Connection": "close"}.items():
                self.send_header(name, value)
            self.end_headers()

        def terminal_stream(self, query):
            """The output of all terminals, on one connection of the window. It has no queue, so a flood cuts nothing off."""
            def gone():  # an open window sends nothing more, so input that can be read and is empty is its end
                return bool(select.select([self.connection], [], [], 0)[0]) and not self.connection.recv(1, socket.MSG_PEEK)

            try:
                stream = home.terminals.stream(query.get("at", ""), gone=gone)
                self.stream_head()
                for event in stream:
                    self.wfile.write(b": alive\n\n" if event is None else f"data: {json.dumps(event)}\n\n".encode())
                    self.wfile.flush()
            except OSError:
                pass  # the window closed

        def events(self):
            """Server-sent events: the browser connects again by itself."""
            q = home.windows.add()
            try:
                self.stream_head()
                while True:
                    try:
                        event = q.get(timeout=15)
                    except queue.Empty:
                        self.wfile.write(b": alive\n\n")
                    else:
                        if event is None:
                            return
                        self.wfile.write(f"data: {json.dumps(event)}\n\n".encode())
                    self.wfile.flush()
            except OSError:
                pass  # the window closed
            finally:
                home.windows.remove(q)

    server = ThreadingHTTPServer(("127.0.0.1", port), Handler)
    server.daemon_threads = True
    return server
