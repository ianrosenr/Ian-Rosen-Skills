// The panes that the owner can move: "Terminal" and "Agent commands". Each one is in the column at the right edge, or at the bottom of the window.
// The owner drags a title bar, or presses its button. Before that, a pane is at the right while nothing is open there, else at the bottom.
import { border } from "./layout.js";
import { h } from "./markdown.js";

const app = document.getElementById("app"), wide = matchMedia("not all and (max-width: 1080px)"); // as layout.css
const places = { right: document.getElementById("right"), bottom: document.getElementById("bottom") };
const ORDER = ["terminal", "commands"]; // two panes in one place
const panes = []; // {name, el, turn, moved}
let itemOpen = false;

const first = (place) => () => places[place].querySelector(".movable");
const borders = { // each place: the border at its edge, and the border between its two panes
  right: [border("right", "Width of the right column", { across: true, sign: -1, panel: () => places.right, box: () => app, controls: "right" }).el,
    border("split-right", "Height of the upper pane", { panel: first("right"), box: () => places.right }).el],
  bottom: [border("bottom", "Height of the bottom panes", { sign: -1, panel: () => places.bottom, box: () => app, controls: "bottom" }).el,
    border("split-bottom", "Width of the left pane", { across: true, panel: first("bottom"), box: () => places.bottom }).el],
};

const placeOf = ({ name }) => !wide.matches ? "bottom" : localStorage.getItem(`place-${name}`) || (itemOpen ? "bottom" : "right");

export function setItemOpen(open) {
  itemOpen = open;
  arrange();
}

// el: the pane, with `hidden` when it is closed. head: its title bar. moved: called after the pane got a new place in the page.
export function movable(name, el, head, moved = () => {}) {
  const pane = { name, el, moved, turn: h("button", { type: "button", className: "btn small plain turn" }) };
  pane.turn.addEventListener("click", () => put(pane, placeOf(pane) === "right" ? "bottom" : "right"));
  el.classList.add("movable");
  head.classList.add("handle");
  head.append(pane.turn);
  head.addEventListener("pointerdown", (e) => drag(e, pane));
  panes.push(pane);
  panes.sort((a, b) => ORDER.indexOf(a.name) - ORDER.indexOf(b.name));
}

export function arrange() {
  const focused = document.activeElement, changed = [];
  for (const [name, place] of Object.entries(places)) {
    const [edge, split] = borders[name], here = panes.filter((p) => !p.el.hidden && placeOf(p) === name);
    const want = here.length ? [edge, here[0].el, ...(here[1] ? [split, here[1].el] : [])] : [];
    if (want.length !== place.children.length || want.some((x, i) => x !== place.children[i])) { // only then: a move loses the focus and the scroll position
      changed.push(...here);
      place.replaceChildren(...want);
    }
    place.hidden = !here.length;
    app.classList.toggle(`has-${name}`, here.length > 0);
  }
  for (const p of panes) {
    const right = placeOf(p) === "right", text = right ? "Move to the bottom" : "Move to the right";
    p.turn.textContent = right ? "⤓" : "⇥";
    p.turn.title = text;
    p.turn.setAttribute("aria-label", text);
  }
  if (focused !== document.activeElement && focused?.isConnected) focused.focus({ preventScroll: true });
  for (const p of changed) p.moved();
}

// The owner chose this place. It wins from now on.
function put(pane, place) {
  localStorage.setItem(`place-${pane.name}`, place);
  arrange();
}

// The place for a drop at this point: near the right edge or near the bottom. In the rest of the window: none.
function zone(e) {
  const right = (innerWidth - e.clientX) / innerWidth, bottom = (innerHeight - e.clientY) / innerHeight;
  return Math.min(right, bottom) > 0.4 ? null : right < bottom ? "right" : "bottom";
}

const mark = h("div", { id: "drop", hidden: true, "aria-hidden": "true" }); // shows the target during a drag
document.body.append(mark);

function drag(e, pane) {
  if (e.button !== 0 || e.ctrlKey || !wide.matches || e.target.closest("button, select")) return;
  e.preventDefault(); // no text gets selected, and the focus stays
  let to = null, moved = false;
  const move = (p) => {
    if (p.pointerId !== e.pointerId) return;
    if (!p.buttons) return stop(); // a menu took the pointerup
    if (!moved && Math.hypot(p.clientX - e.clientX, p.clientY - e.clientY) < 8) return; // a click is no drag
    moved = true;
    document.documentElement.dataset.drag = "pane";
    to = zone(p);
    mark.hidden = !to;
    mark.className = to || "";
    mark.textContent = to === "right" ? "Right" : "Bottom";
  };
  const drop = (p) => {
    if (p.pointerId !== e.pointerId) return;
    stop();
    if (to) put(pane, to);
  };
  const key = (k) => {
    if (k.key !== "Escape") return;
    k.stopPropagation(); // Escape ends the drag only, not the open item
    stop();
  };
  const stop = () => {
    delete document.documentElement.dataset.drag;
    mark.hidden = true;
    removeEventListener("pointermove", move);
    removeEventListener("pointerup", drop);
    removeEventListener("pointercancel", stop);
    removeEventListener("keydown", key, true);
  };
  addEventListener("pointermove", move);
  addEventListener("pointerup", drop);
  addEventListener("pointercancel", stop);
  addEventListener("keydown", key, true);
}

wide.addEventListener("change", arrange);
