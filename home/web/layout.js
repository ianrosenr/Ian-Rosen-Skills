// The borders between the panels. The owner drags one, or moves it with the arrow keys. A double click gives the normal size. CSS sets the limits (layout.css).
import { h } from "./markdown.js";

const app = document.getElementById("app"), pane = document.getElementById("pane");

// sign: 1 when the panel grows as the border moves right or down. panel, box: the size is a percent of box.
function border(name, label, sign, panel, box, controls) {
  const across = name === "rail" || name === "pane", side = across ? "width" : "height", key = `size-${name}`;
  const el = h("div", { className: `border of-${name}`, role: "separator", tabIndex: 0, "aria-label": label, "aria-orientation": across ? "vertical" : "horizontal", "aria-controls": controls, "aria-valuemin": 0, "aria-valuemax": 100 });
  const size = (of) => of()?.getBoundingClientRect()[side] || 0; // 0: not on the screen
  const tell = () => { if (size(panel)) el.setAttribute("aria-valuenow", Math.round(size(panel) / size(box) * 100)); };
  const set = (percent) => app.style.setProperty(`--${name}`, `${percent}%`);

  function change(px, anchors) {
    if (!size(panel)) return;
    reading(anchors, () => {
      set(Math.max(1, px) / size(box) * 100); // below 0 is not valid CSS
      const got = size(panel) / size(box) * 100; // keep what CSS allowed
      set(got);
      localStorage.setItem(key, got);
    });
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
    reading(new Map(), () => { app.style.removeProperty(`--${name}`); localStorage.removeItem(key); });
    tell();
  });
  el.addEventListener("focus", tell);

  const stored = Number(localStorage.getItem(key));
  if (Number.isFinite(stored) && stored > 0) set(stored);
  return { el, tell };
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

const rail = border("rail", "Width of the list", 1, () => document.getElementById("rail"), () => app, "rail");
const item = border("pane", "Width of the open item", -1, () => pane, () => app, "pane");
const card = border("card", "Height of the facts of the item", 1, () => pane.querySelector(".card"), () => pane);
const dock = border("dock", "Height of the terminal", -1, () => document.getElementById("dock"), () => document.getElementById("mid"), "dock");
document.getElementById("dock").before(dock.el);
document.getElementById("rail").after(rail.el);
pane.before(item.el);
rail.tell();

export const cardBorder = card.el; // app.js puts it after the card at each redraw
