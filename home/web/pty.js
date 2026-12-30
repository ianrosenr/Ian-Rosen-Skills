// The terminals of the window: real shells, drawn by xterm.js. Not the agent commands (agent_commands.js).
// All terminals share one stream for their output. Input goes in order, one request at a time for each terminal.
import { h } from "./markdown.js";
import { arrange, movable } from "./panes.js";
import { FitAddon } from "./xterm-fit.js";
import { Terminal } from "./xterm.js";

const PART = 65536; // characters of input in one request: far below the limit of the server, also when JSON makes it longer
const SHOWN = "terminals-shown";
// The key that opens the terminals. It is not a cookie: a browser sends a cookie to each server on 127.0.0.1.
const KEY = "terminals-key", HEADER = "X-Terminal-Key";
// "name:secret" of this browser. With it the app proves that it is the app: see known().
const PEER = "terminals-peer";
const key = () => localStorage.getItem(PEER) ? localStorage.getItem(KEY) || "" : "";
const LOOK = { fontFamily: "ui-monospace, SFMono-Regular, Menlo, monospace", fontSize: 13, scrollback: 5000 };
const dock = document.getElementById("dock");
const views = new Map(); // id -> {el, term, fit, at, ...}
let list = [], current = null, stream = null, retry = null, ask, toast, changed;

const pick = h("select", { "aria-label": "Open terminals", onchange: () => show(pick.value) });
let sure = null;
const end = h("button", { type: "button", className: "btn small", title: "End the shell of this terminal and its programs", onclick: () => close() }, "Close terminal");
const hide = h("button", { type: "button", className: "btn small plain", title: "Hide the pane. The programs go on", onclick: () => toggle(false) }, "Hide");
const screens = h("div", { className: "screens" });

// tools: ask(path, data), toast(text), and changed(), which draws the list on the left again.
export function setUp(tools) {
  ({ ask, toast, changed } = tools);
  const head = h("header", { className: "head" }, h("h2", {}, "Terminal"), pick, end, hide);
  dock.replaceChildren(head, screens);
  movable("terminal", dock, head);
  new ResizeObserver(() => fit()).observe(screens);
  document.addEventListener("visibilitychange", () => connect(true));
}

export const count = () => list.length;
export const hidden = () => dock.hidden;

export function set(terminals) {
  list = terminals;
  for (const [id, v] of views) if (!list.some((t) => t.id === id)) { v.term.dispose(); v.el.remove(); views.delete(id); }
  if (!list.some((t) => t.id === current)) current = list.at(-1)?.id || null;
  if (!list.length) toggle(false);
  else if (dock.hidden && localStorage.getItem(SHOWN) && key()) toggle(true); // it was open before the reload of the page
  else draw();
  changed();
}

// A browser with no key, or with one that the app does not know: the owner allows it, in a dialog of the Mac.
// The page and the dialog show the same code, so the owner does not allow the request of another browser.
async function unlock() {
  if (key()) return;
  const code = String(crypto.getRandomValues(new Uint16Array(1))[0] % 10000).padStart(4, "0");
  toast(`Your Mac asks now. Press Allow only when it shows the code ${code}.`, 60000);
  const given = await ask("unlock", { code });
  localStorage.setItem(KEY, given.terminals);
  localStorage.setItem(PEER, given.peer);
  toast("", 0);
}

const hex = (bytes) => [...new Uint8Array(bytes)].map((b) => b.toString(16).padStart(2, "0")).join("");

// Another program can listen on the port of the app while the app is down. So the key goes out only after
// the one who answers proves that it has the secret of this browser. The secret itself does not go out.
async function known(allowUnlock = false) {
  if (!key()) return; // nothing secret goes out
  const [name, secret] = localStorage.getItem(PEER).split(":"), nonce = hex(crypto.getRandomValues(new Uint8Array(16))), text = new TextEncoder();
  const r = await fetch(`/api/peer?name=${name}&nonce=${nonce}`);
  const signer = await crypto.subtle.importKey("raw", text.encode(secret), { name: "HMAC", hash: "SHA-256" }, false, ["sign"]);
  if (!r.ok) throw new Error("The app does not answer");
  if ((await r.json()).proof === hex(await crypto.subtle.sign("HMAC", signer, text.encode(nonce)))) return;
  if (!allowUnlock) throw new Error("The app does not answer");
  // Only a click on Terminal can replace the stored proof and key.
  localStorage.removeItem(KEY);
  localStorage.removeItem(PEER);
}

// A request of a terminal, with the key.
async function call(path, data) {
  await known();
  try {
    return await ask(path, data, { [HEADER]: key() });
  } catch (error) {
    if (error.status === 403) localStorage.removeItem(KEY);
    throw error;
  }
}

export async function open(repo) {
  await known(true);
  const make = async () => { await unlock(); return call("terminal_open", { repo, ...measure() }); };
  const had = key();
  // Again only when the app did not know the stored key. A "No" in the dialog ends it.
  const { id } = await make().catch((error) => { if (!had || key()) throw error; return make(); });
  if (!list.some((t) => t.id === id)) list = [...list, { id, repo, title: repo || "Terminal", ended: false }]; // the list of the app comes right after
  current = id;
  toggle(true);
  views.get(id)?.term.focus();
}

// The size that a terminal gets in the pane, so a new shell starts with it. The pane can be hidden now.
function measure() {
  const was = dock.hidden, term = new Terminal(LOOK), fitter = new FitAddon(), el = h("div", { className: "screen" });
  dock.hidden = false;
  arrange();
  const others = [...screens.children].filter((x) => !x.hidden);
  for (const x of others) x.hidden = true;
  screens.append(el);
  term.loadAddon(fitter);
  term.open(el);
  const { cols, rows } = fitter.proposeDimensions() || { cols: 80, rows: 24 };
  term.dispose();
  el.remove();
  for (const x of others) x.hidden = false;
  dock.hidden = was;
  arrange();
  return { cols, rows };
}

export async function reveal() {
  await unlock();
  toggle(true);
  views.get(current)?.term.focus();
}

function toggle(on) {
  dock.hidden = !on;
  localStorage.setItem(SHOWN, on ? "yes" : "");
  arrange(); // the pane must be on the screen before xterm.js draws in it
  draw();
  connect();
  changed();
}

function show(id) {
  current = id;
  draw();
  views.get(id)?.term.focus();
}

function draw() {
  arm(null);
  pick.replaceChildren(...list.map((t) => h("option", { value: t.id }, t.ended ? `${t.title} (the shell ended)` : t.title)));
  if (dock.hidden || !current) return;
  pick.value = current;
  const v = view(current);
  for (const other of views.values()) other.el.hidden = other !== v;
  if (!v.opened) { v.opened = true; v.term.open(v.el); v.term.textarea.addEventListener("focus", () => { v.size = ""; fit(); }); } // another window can have changed the size
  fit();
}

// The first press asks, the second one ends the terminal.
function arm(id) {
  clearTimeout(sure?.timer);
  sure = id ? { id, timer: setTimeout(() => arm(null), 4000) } : null;
  end.textContent = sure ? "Yes, end its programs" : "Close terminal";
  end.classList.toggle("sure", Boolean(sure));
}

async function close() {
  if (sure?.id !== current) return arm(current);
  const id = current;
  arm(null);
  try { await call("terminal_close", { id }); } catch (error) { toast(error.message); }
}

function view(id) {
  if (views.has(id)) return views.get(id);
  const term = new Terminal(LOOK), fitter = new FitAddon();
  term.loadAddon(fitter);
  const v = { id, term, fit: fitter, el: h("div", { className: "screen", hidden: true }), at: 0, got: false, until: 0, ready: false, muted: 0, input: "", sends: false, size: "", next: null, resizes: false, opened: false };
  term.onData((data) => { if (!v.muted) { v.input += data; send(v); } });
  screens.append(v.el);
  views.set(id, v);
  return v;
}

async function send(v) {
  if (v.sends) return;
  v.sends = true;
  try {
    while (v.input) {
      const cut = /[\uD800-\uDBFF]/.test(v.input[PART - 1] || "") ? PART - 1 : PART; // not in the middle of a character
      const data = v.input.slice(0, cut);
      v.input = v.input.slice(cut);
      await call("terminal_input", { id: v.id, data });
    }
  } catch (error) {
    v.input = ""; // the rest of a paste would come with a hole
    toast(error.message);
  }
  v.sends = false;
}

function fit() {
  const v = views.get(current);
  if (dock.hidden || !v?.opened || !v.ready || !screens.offsetHeight) return; // not before the old output is in, at its own size
  v.fit.fit();
  const { cols, rows } = v.term, size = `${cols}x${rows}`;
  if (size === v.size) return;
  v.size = size;
  v.next = { id: v.id, cols, rows };
  resize(v);
}

// One request at a time: of two requests at once, the app can get the older size last.
async function resize(v) {
  if (v.resizes) return;
  v.resizes = true;
  while (v.next) {
    const next = v.next;
    v.next = null;
    await call("terminal_resize", next).catch(() => { v.size = ""; });
  }
  v.resizes = false;
}

// The stream is open only while the pane is on the screen: a browser allows only 6 connections to the app.
function connect() {
  const wanted = !dock.hidden && !document.hidden;
  if (!wanted) { stream?.abort(); stream = null; clearTimeout(retry); return; }
  if (stream) return;
  clearTimeout(retry);
  read((stream = new AbortController()));
}

// Not an EventSource: it cannot send the key.
async function read(mine) {
  const at = [...views.values()].filter((v) => v.got).map((v) => `${v.id}:${v.at}`).join(",");
  for (const v of views.values()) v.behind = true; // the next output is what the window missed
  try {
    await known();
    const r = await fetch(`/api/terminal_stream?at=${encodeURIComponent(at)}`, { headers: { [HEADER]: key() }, signal: mine.signal });
    if (r.status === 403) {
      localStorage.removeItem(KEY);
      toggle(false);
      return toast((await r.json()).error);
    }
    if (!r.ok) throw new Error();
    const reader = r.body.pipeThrough(new TextDecoderStream()).getReader();
    let text = "";
    for (let part = await reader.read(); !part.done; part = await reader.read()) {
      const events = (text + part.value).split("\n\n");
      text = events.pop(); // not complete yet
      for (const event of events) if (event.startsWith("data: ")) take(JSON.parse(event.slice(6)));
    }
  } catch {
    // the app is closed, or this window closed the stream
  }
  if (stream !== mine) return; // closed on purpose
  stream = null;
  retry = setTimeout(connect, 2000);
}

function take(m) {
  const v = view(m.id), { term } = v;
  // The first output, output after a gap, and output that came while the stream was closed: each part has the size
  // that the program wrote it for. The pane fits after it. A terminal that is not on the screen always has the size of the part.
  const fresh = !v.got || m.reset;
  if (fresh) v.size = ""; // the window then sets its size again, also when it did not change
  if (fresh || v.behind) { v.got = true; v.behind = false; v.ready = false; v.until = m.end; }
  v.at = m.at;
  if (m.reset) term.write("\x1bc");
  if (!v.ready || m.id !== current) term.write("", () => term.resize(m.cols, m.rows));
  // Output that a window got before can hold a question to the terminal. The answer of this time must not reach the shell.
  if (m.old) term.write("", () => { v.muted += 1; });
  term.write(Uint8Array.from(atob(m.data), (c) => c.charCodeAt(0)));
  if (m.old) term.write("", () => { v.muted -= 1; });
  if (!v.ready && m.at >= v.until) term.write("", () => { v.ready = true; if (v.id === current) fit(); });
}
