// The borders between the panels. The owner drags one, or moves it with the arrow keys. A double click gives the normal size. CSS sets the limits (layout.css).
// A new border is one call of border().
import { h } from "./markdown.js";

const app = document.getElementById("app"), pane = document.getElementById("pane");

// panel, box: give the element that changes its size, and the one around it. sign: 1 when the panel grows as the border moves right or down.
// across: it changes a width, else a height. The size is a percent of box, in --name on #app, and layout.css uses it.
// own: the size is in pixels, in --size on the panel. For a panel that app.js draws again: call apply() after that. limit: the largest size in pixels.
// grows: layout.css also gets --name-grow, so a panel with a set size does not grow.
export function border(name, label, { sign = 1, panel, box, controls, across = false, own = false, grows = false, limit }) {
  const side = across ? "width" : "height", key = `size-${name}`;
  const el = h("div", { className: `border ${across ? "upright" : "level"} of-${own ? "group" : name}`, role: "separator", tabIndex: 0, "aria-label": label, "aria-orientation": across ? "vertical" : "horizontal", "aria-controls": controls, "aria-valuemin": 0, "aria-valuemax": 100 });
  const size = (of) => of()?.getBoundingClientRect()[side] || 0; // 0: not on the screen
  const tell = () => { if (size(panel)) el.setAttribute("aria-valuenow", Math.min(100, Math.round(size(panel) / size(box) * 100))); };
  const value = (px) => (own ? px : px / size(box) * 100);
  const stored = Number(localStorage.getItem(key));
  let kept = Number.isFinite(stored) && stored > 0 ? stored : 0;

  function set(v) {
    kept = v;
    if (own) {
      panel().style.setProperty("--size", `${v}px`);
      panel().dataset.sized = "";
      return;
    }
    app.style.setProperty(`--${name}`, `${v}%`);
    if (!across) box().setAttribute(`data-${name}`, ""); // layout.css: the chat in it can then get smaller
    if (grows) app.style.setProperty(`--${name}-grow`, "0");
  }

  function unset() {
    kept = 0;
    localStorage.removeItem(key);
    if (own) {
      panel()?.style.removeProperty("--size");
      delete panel()?.dataset.sized;
      return;
    }
    for (const x of [`--${name}`, `--${name}-grow`]) app.style.removeProperty(x);
    if (!across) box().removeAttribute(`data-${name}`);
  }

  function change(px, anchors) {
    if (!size(panel)) return;
    reading(anchors, () => keepPlace(() => {
      const want = limit ? Math.min(px, Math.max(limit(), size(panel))) : px;
      set(value(Math.max(1, want))); // below 0 is not valid CSS
      const got = value(size(panel)); // keep what CSS allowed
      set(got);
      localStorage.setItem(key, got);
    }));
    tell();
  }

  el.addEventListener("pointerdown", (e) => {
    if (e.button !== 0 || e.ctrlKey || document.documentElement.dataset.drag) return; // Ctrl+click on a Mac opens the menu
    e.preventDefault(); // no text gets selected, and the focus and a draft stay
    const at = (p) => (across ? p.clientX : p.clientY), from = at(e), start = size(panel), anchors = new Map();
    let moved = false;
    const move = (p) => {
      if (p.pointerId === e.pointerId && !p.buttons) return end(p); // a menu took the pointerup
      if (p.pointerId !== e.pointerId || (!moved && at(p) === from)) return;
      moved = true;
      change(start + sign * (at(p) - from), anchors);
    };
    const end = (p) => {
      if (p.pointerId !== e.pointerId) return;
      delete document.documentElement.dataset.drag;
      if (moved) reading(anchors, () => {}); // the messages off the screen get their real height again
      delete el.dataset.on;
      removeEventListener("pointermove", move);
      removeEventListener("pointerup", end);
      removeEventListener("pointercancel", end);
    };
    document.documentElement.dataset.drag = side;
    el.dataset.on = ""; // its line stays visible
    addEventListener("pointermove", move); // on window: a redraw can take the border out during a drag
    addEventListener("pointerup", end);
    addEventListener("pointercancel", end);
  });
  el.addEventListener("keydown", (e) => {
    const step = (across ? { ArrowLeft: -16, ArrowRight: 16 } : { ArrowUp: -16, ArrowDown: 16 })[e.key];
    if (!step || e.metaKey || e.altKey || e.ctrlKey || e.shiftKey) return; // for example Cmd+Left goes back in the browser
    e.preventDefault();
    change(size(panel) + sign * step, new Map());
  });
  el.addEventListener("dblclick", () => {
    reading(new Map(), () => keepPlace(unset));
    tell();
  });
  el.addEventListener("focus", tell);

  const apply = () => { if (kept && (!own || panel())) set(kept); }; // on #app, it also waits for a panel that comes later
  apply();
  return { el, tell, apply };
}

const nearEnd = (log) => log.scrollHeight - log.scrollTop - log.clientHeight <= 2;

// Where the owner reads: the deepest element at the top of the visible part, and how far in it the top is.
function anchor(box) {
  if (box.matches(".log, .term") && nearEnd(box)) return { end: true };
  if (!box.scrollTop) return {};
  const top = box.getBoundingClientRect().top;
  let el = box, next = box;
  while (next && el.getBoundingClientRect().top <= top) {
    next = [...el.children].find((c) => c.checkVisibility() && getComputedStyle(c).display !== "inline" && c.getBoundingClientRect().bottom > top);
    el = next || el;
  }
  const r = el.getBoundingClientRect();
  return el === box ? {} : { el, share: (top - r.top) / r.height };
}

// Changes a size. Each chat and card on the screen stays at the same place in its text. anchors: the same for a whole drag.
function reading(anchors, work) {
  const boxes = [...app.querySelectorAll(".log, .card, .term")].filter((b) => b.offsetHeight);
  for (const b of boxes) if (!anchors.has(b) || (anchors.get(b).el && !anchors.get(b).el.isConnected)) anchors.set(b, anchor(b));
  work();
  for (const b of boxes) {
    const { end, el, share } = anchors.get(b);
    if (end) b.scrollTop = b.scrollHeight;
    else if (el) { const r = el.getBoundingClientRect(); b.scrollTop += r.top + share * r.height - b.getBoundingClientRect().top; }
  }
}

const list = document.getElementById("rail"), lead = document.getElementById("lead");
const rail = border("rail", "Width of the list", { across: true, panel: () => list, box: () => app, controls: "rail" });
const item = border("pane", "Width of the open item", { across: true, sign: -1, panel: () => pane, box: () => app, controls: "pane" });
const card = border("card", "Height of the facts of the item", { panel: () => pane.querySelector(".card"), box: () => pane });
const commands = (name, of, within) => border(name, `Height of the commands of the ${of}`, { sign: -1, grows: true, panel: () => within.querySelector(".term-place"), box: () => within }).el;
list.after(rail.el);
pane.before(item.el);
rail.tell();

export const cardBorder = card.el; // app.js puts it after the card at each redraw
export const commandBorders = { lead: commands("term-lead", "lead agent", lead), pane: commands("term-item", "item", pane) };

const groups = new Map(); // name -> its border

function groupBorder(name) {
  const panel = () => list.querySelector(`[data-group="${name}"]`);
  const label = name === "usage" ? "Height of the usage of your plans" : `Height of ${name}`;
  // The largest size keeps the border in the window.
  if (!groups.has(name)) groups.set(name, border(`group-${name}`, label, { own: true, panel, box: () => list, limit: () => list.getBoundingClientRect().bottom - panel().getBoundingClientRect().top - 24 }));
  return groups.get(name);
}

// A smaller group at the end of the list lets the list scroll back, and its border then stays away from the pointer.
// So the list keeps its scroll position, with empty space at its end. The space goes away as the owner scrolls up.
function keepPlace(work) {
  const top = list.scrollTop;
  // Room for each position, during the change. More padding than this would make the list, and thus the window, taller.
  list.style.paddingBottom = `${Math.max(0, list.clientHeight - parseFloat(getComputedStyle(list).paddingTop))}px`;
  work();
  list.scrollTop = top;
  trimSpace();
}

function trimSpace() {
  if (!list.style.paddingBottom) return;
  const space = parseFloat(list.style.paddingBottom), top = list.scrollTop;
  list.style.paddingBottom = "";
  const normal = parseFloat(getComputedStyle(list).paddingBottom), missing = top + list.clientHeight - list.scrollHeight;
  if (missing <= 0) return;
  list.style.paddingBottom = `${Math.min(space, normal + missing)}px`;
  list.scrollTop = top;
}
list.addEventListener("scroll", trimSpace);

// Draws the list on the left again, with a border below the usage and each group. The sizes, each scroll position and the focus on a border stay.
export function drawList(parts) {
  const focus = list.contains(document.activeElement) && document.activeElement.matches(".border") ? document.activeElement : null;
  const top = list.scrollTop, tops = new Map([...list.querySelectorAll(":scope > [data-group]")].map((x) => [x.dataset.group, x.scrollTop]));
  const found = [];
  for (const part of parts) {
    if (part.matches(".usage")) part.dataset.group = "usage";
    else if (part.matches(".group")) part.dataset.group = part.querySelector("h2").textContent.replace(/ \(\d+\)$/, ""); // the count changes
    if (part.dataset.group) found.push(part);
  }
  list.replaceChildren(...parts.flatMap((part) => (part.dataset.group ? [part, groupBorder(part.dataset.group).el] : [part])));
  for (const part of found) {
    groups.get(part.dataset.group).apply();
    part.scrollTop = tops.get(part.dataset.group) || 0;
  }
  list.scrollTop = top;
  focus?.focus({ preventScroll: true });
}
