// How much of each plan is used, as a small runner game: the bird runs to the cactus, and the cactus is the end of the limit.
// The text of each row has all facts. The picture only repeats them, so a screen reader does not get it.
import { h } from "./markdown.js";

const OLD = 11 * 60; // seconds: two reads of the app did not come (home/usage.py)

// Own pixel art. One character is one pixel, and its letter is its color (usage.css).
const BODY = ["........rr..", ".......bbbb.", ".......bbeb.", "b......bbbyy", "bb....bbbb..", "bbbbbbbbbb..", ".bbwwwwbbb..", "..bbwwbbb...", "...bbbbb...."];
const BIRD = [[...BODY, "...y...y....", "..yy...yy..."], [...BODY, "....y.y.....", "....yy.y...."]];
const CACTUS = ["...c...", ".c.c...", ".c.c.c.", ".c.c.c.", ".ccc.c.", "...ccc.", "...c...", "...c...", "...c..."];

const usagePanel = h("section", { className: "usage", "aria-label": "How much of your plans is used" });
let all = {}, drawn = "";

function picture(rows, name) {
  const svg = document.createElementNS("http://www.w3.org/2000/svg", "svg");
  svg.setAttribute("class", name);
  svg.setAttribute("viewBox", `0 0 ${rows[0].length} ${rows.length}`);
  rows.forEach((row, y) => [...row].forEach((letter, x) => {
    if (letter === ".") return;
    const pixel = document.createElementNS(svg.namespaceURI, "rect");
    for (const [k, v] of Object.entries({ class: letter, x, y, width: 1, height: 1 })) pixel.setAttribute(k, v);
    svg.append(pixel);
  }));
  return svg;
}

const time = (at, day) => new Date(at * 1000).toLocaleString([], { ...(day ? { month: "short", day: "numeric" } : {}), hour: "numeric", minute: "2-digit" });
const today = (at) => new Date(at * 1000).toDateString() === new Date().toDateString();
const when = (at) => time(at, !today(at));

// What a row shows now. The time of a limit passed -> its number is not true any more, and the next read gives the new one.
function facts(limit, old) {
  const known = typeof limit.percent === "number" && !(limit.resets && limit.resets * 1000 <= Date.now());
  if (!known) return { name: limit.name, percent: null, used: "not known", resets: "", look: "unknown" };
  const percent = limit.percent >= 100 ? limit.percent : Math.floor(limit.percent); // 99.6 is not full
  return { name: limit.name, percent, used: `${percent}% used`, resets: limit.resets ? `resets ${when(limit.resets)}` : "reset time not known", look: `${percent >= 100 ? "full" : percent >= 80 ? "near" : "fine"}${old ? " old" : ""}` };
}

function row(f) {
  const lane = h("div", { className: "lane", "aria-hidden": "true" }, h("div", { className: "ground" }), h("div", { className: "bird" }, BIRD.map((x) => picture(x, "step"))), picture(CACTUS, "cactus"));
  lane.style.setProperty("--used", Math.min(Math.max(f.percent ?? 0, 0), 100) / 100);
  return h("li", { className: f.look }, h("div", { className: "words" }, h("span", {}, f.name), " ", h("strong", {}, f.used)), lane, " ", h("span", { className: "resets" }, f.resets));
}

function note(p, old) {
  if (!p.limits) return p.error ? `Not known. ${p.error}` : "Reads the numbers…";
  if (old) return `Old numbers, from ${when(p.at)}. ${p.error}`;
  return p.limits.length ? "" : "This plan shows no limit.";
}

function draw() {
  const now = Object.values(all).map((p) => {
    const old = Boolean(p.limits && (p.error || Date.now() / 1000 - p.at > OLD));
    return { name: p.name, note: note(p, old), rows: (p.limits || []).map((x) => facts(x, old)) };
  });
  if (JSON.stringify(now) === drawn) return; // the birds run on
  drawn = JSON.stringify(now);
  usagePanel.hidden = !now.length;
  usagePanel.replaceChildren(...now.map((p) => h("div", {}, h("h2", {}, p.name), p.note ? h("p", {}, p.note) : null, p.rows.length ? h("ul", {}, p.rows.map(row)) : null)));
}

function takeUsage(usage) {
  all = usage;
  draw();
}

const still = matchMedia("(prefers-reduced-motion: reduce)"); // the Mac asks for less motion
setInterval(() => { if (!document.hidden && !still.matches) usagePanel.classList.toggle("two"); }, 200);
document.addEventListener("visibilitychange", () => { if (!document.hidden) draw(); });
setInterval(() => { if (!document.hidden) draw(); }, 15000); // a number gets old with no message

export { takeUsage, usagePanel };
