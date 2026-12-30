// The pane "Agent commands": each command of the agent of one chat, with its output. It only shows. All texts go in as text, never as HTML.
import { h } from "./markdown.js";
import { arrange, movable } from "./panes.js";

const SHOWN = 100; // as home/commands.py
const STATE = { works: ["works", ""], ok: ["succeeded", "good"], failed: ["failed", "bad"], refused: ["refused", "warn"], stopped: ["stopped", "warn"] };

function output(c) {
  if (c.output) return h("pre", { tabIndex: 0, "aria-label": "Output" }, c.output);
  const text = c.state === "works" ? "The output shows when the command ends." : c.state === "refused" ? "It did not run. No reason is given." : c.state === "stopped" ? "It was stopped before its end. Its output is not known."
    : c.output === null ? "The agent program did not give the output of this command." : "No output.";
  return h("p", { className: "empty" }, text);
}

function fill(row, c) {
  const [word, style] = STATE[c.state];
  row.replaceChildren(...[
    h("div", { className: "ran" }, h("pre", {}, c.command), h("span", { className: `state ${style}` }, c.code ? `${word} (exit code ${c.code})` : word)),
    c.cut ? h("p", { className: "warn" }, `Too long for the pane: ${c.cut.toLocaleString()} characters are cut from the middle.`) : null,
    c.state === "refused" && c.output ? h("p", { className: "empty" }, "It did not run. The reason:") : null, output(c)].filter(Boolean));
}

export class AgentCommands {
  // get: asks the app for the commands of the chat.
  constructor(get) {
    this.get = get;
    this.rows = new Map(); // id -> {el, drawn}
    this.waiting = null; // the commands that come while the app gives the list
    this.none = h("p", { className: "empty" }, "No command is kept for this chat. A new one shows here when the agent runs it.");
    this.list = h("div", {}, this.none);
    this.el = h("section", { className: "term", tabIndex: 0, "aria-label": "Commands of the agent", onscroll: () => { this.place = this.atEnd() ? null : this.el.scrollTop; } }, this.list);
    this.place = null; // what the owner reads. null: the end
  }

  atEnd() { return this.el.scrollHeight - this.el.scrollTop - this.el.clientHeight < 60; }

  // An element that comes back in the page starts at its top.
  shown() { this.el.scrollTop = this.place ?? this.el.scrollHeight; }

  // One after the other: two at the same time would share this.waiting.
  load() {
    this.loading = (this.loading || Promise.resolve()).catch(() => {}).then(() => this.read());
    return this.loading;
  }

  async read() {
    this.waiting = [];
    try {
      const { commands } = await this.get(), ids = new Set(commands.map((c) => c.id));
      if (!commands.length) this.clear();
      for (const [id, row] of this.rows) if (!ids.has(id)) { row.el.remove(); this.rows.delete(id); }
      this.keep(() => commands.forEach((c) => this.draw(c)));
    } finally {
      const late = this.waiting;
      this.waiting = null;
      late.forEach((c) => this.take(c));
    }
  }

  take(c) {
    if (this.waiting) this.waiting.push(c);
    else this.keep(() => this.draw(c));
  }

  clear() {
    this.rows.clear();
    this.list.replaceChildren(this.none);
  }

  draw(c) {
    const now = JSON.stringify(c), row = this.rows.get(c.id) || { el: h("article", {}), drawn: "" };
    if (row.drawn === now) return;
    row.drawn = now;
    const above = row.el.isConnected && row.el.offsetTop + row.el.offsetHeight <= this.el.scrollTop, height = row.el.offsetHeight;
    fill(row.el, c);
    if (above) this.el.scrollTop += row.el.offsetHeight - height; // what the owner reads stays in its place
    if (!this.rows.has(c.id)) this.list.append(row.el);
    this.rows.set(c.id, row);
    this.none.remove();
  }

  keep(work) {
    const { el } = this, end = el.isConnected ? this.atEnd() : this.place === null;
    work();
    if (!end) return;
    for (const [id, row] of [...this.rows].slice(0, -SHOWN)) { row.el.remove(); this.rows.delete(id); }
    el.scrollTop = el.scrollHeight;
  }
}

// The pane shows the commands of one chat at a time.
const pane = document.getElementById("commands"), of = h("p", {}), holds = h("div", { className: "holds" });
const head = h("header", { className: "head" }, h("h2", {}, "Agent commands"), of, h("button", { type: "button", className: "btn small plain", title: "Close this pane", onclick: () => closeCommands() }, "Close"));
let shown = null; // {chat, panel}
pane.replaceChildren(head, holds);
movable("commands", pane, head, () => shown?.panel.shown());

export const commandsOf = () => shown?.chat;
export const takeCommand = (chat, command) => { if (shown?.chat === chat) shown.panel.take(command); };
export const clearCommands = (chat) => { if (shown?.chat === chat) shown.panel.clear(); };
export const reloadCommands = () => shown?.panel.load().catch(() => closeCommands());

function pressed() {
  for (const b of document.querySelectorAll("[data-commands]")) b.setAttribute("aria-pressed", String(b.dataset.commands === shown?.chat));
}

// The button of a chat: it opens the pane for this chat, or closes it. get: asks the app for the commands of the chat.
export async function toggleCommands(chat, title, get) {
  if (shown?.chat === chat) return closeCommands();
  shown = { chat, panel: new AgentCommands(get) };
  of.textContent = title;
  holds.replaceChildren(shown.panel.el);
  pane.hidden = false;
  arrange();
  pressed();
  shown.panel.shown();
  await shown.panel.load();
}

// chat: close only when the pane shows this chat. Nothing: close it.
export function closeCommands(chat) {
  if (chat && shown?.chat !== chat) return;
  shown = null;
  pane.hidden = true;
  holds.replaceChildren();
  arrange();
  pressed();
}
