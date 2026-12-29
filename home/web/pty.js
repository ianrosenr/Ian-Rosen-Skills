// The terminals of the window: real shells, drawn by xterm.js. Not the agent commands (agent_commands.js).
// All terminals share one stream for their output. Input goes in order, one request at a time for each terminal.
import { h } from "./markdown.js";
import { FitAddon } from "./xterm-fit.js";
import { Terminal } from "./xterm.js";

const PART = 65536; // characters of input in one request: far below the limit of the server, also when JSON makes it longer
const SHOWN = "terminals-shown";
const dock = document.getElementById("dock");
const views = new Map(); // id -> {el, term, fit, at, ...}
let list = [], current = null, stream = null, retry = null, ask, toast, changed;

const pick = h("select", { "aria-label": "Open terminals", onchange: () => show(pick.value) });
let sure = null;
const end = h("button", { type: "button", className: "btn small", title: "End the shell of this terminal and its programs", onclick: () => close() }, "Close terminal");
const hide = h("button", { type: "button", className: "btn small plain", title: "Hide the panel. The programs go on", onclick: () => toggle(false) }, "Hide");
const screens = h("div", { className: "screens" });

// tools: ask(path, data), toast(text), and changed(), which draws the list on the left again.
export function setUp(tools) {
  ({ ask, toast, changed } = tools);
  dock.replaceChildren(h("header", { className: "head" }, pick, end, hide), screens);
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
  else if (dock.hidden && localStorage.getItem(SHOWN)) toggle(true); // it was open before the reload of the page
  else draw();
  changed();
}

export async function open(repo) {
  const { id } = await ask("terminal_open", { repo, cols: 80, rows: 24 }); // the panel gives its real size at once
  if (!list.some((t) => t.id === id)) list = [...list, { id, repo, title: repo, ended: false }]; // the list of the app comes right after
  current = id;
  toggle(true);
  views.get(id)?.term.focus();
}

export function toggle(on) {
  dock.hidden = !on;
  localStorage.setItem(SHOWN, on ? "yes" : "");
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
  try { await ask("terminal_close", { id }); } catch (error) { toast(error.message); }
}

function view(id) {
  if (views.has(id)) return views.get(id);
  const term = new Terminal({ fontFamily: "ui-monospace, SFMono-Regular, Menlo, monospace", fontSize: 13, scrollback: 5000 }), fitter = new FitAddon();
  term.loadAddon(fitter);
  const v = { id, term, fit: fitter, el: h("div", { className: "screen", hidden: true }), at: 0, muted: 0, input: "", sends: false, size: "", opened: false };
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
      await ask("terminal_input", { id: v.id, data });
    }
  } catch (error) {
    v.input = ""; // the rest of a paste would come with a hole
    toast(error.message);
  }
  v.sends = false;
}

function fit() {
  const v = views.get(current);
  if (dock.hidden || !v?.opened || !screens.offsetHeight) return;
  v.fit.fit();
  const { cols, rows } = v.term, size = `${cols}x${rows}`;
  if (size === v.size) return;
  v.size = size;
  ask("terminal_resize", { id: v.id, cols, rows }).catch(() => { v.size = ""; });
}

// The stream is open only while the panel is on the screen: a browser allows only 6 connections to the app.
function connect() {
  const wanted = !dock.hidden && !document.hidden;
  if (!wanted) { stream?.close(); stream = null; clearTimeout(retry); return; }
  if (stream) return;
  clearTimeout(retry);
  const at = [...views.values()].map((v) => `${v.id}:${v.at}`).join(",");
  stream = new EventSource(`/api/terminal_stream?at=${encodeURIComponent(at)}`);
  stream.onmessage = (e) => take(JSON.parse(e.data));
  // Not the automatic new try of the browser: its address has old positions.
  stream.onerror = () => { stream.close(); stream = null; retry = setTimeout(connect, 2000); };
}

function take(m) {
  const v = view(m.id), { term } = v;
  v.at = m.at;
  if (m.reset) term.write("\x1bc");
  // Output that a window got before can hold a question to the terminal. The answer of this time must not reach the shell.
  if (m.old) term.write("", () => { v.muted += 1; });
  term.write(Uint8Array.from(atob(m.data), (c) => c.charCodeAt(0)));
  if (m.old) term.write("", () => { v.muted -= 1; });
}
