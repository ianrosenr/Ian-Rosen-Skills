// Shows the Markdown of an agent or a PR. It builds elements and never uses HTML of the text, so a text cannot run code.

export function h(tag, props = {}, ...children) {
  const el = document.createElement(tag);
  for (const [k, v] of Object.entries(props || {})) {
    if (v === undefined || v === null || v === false) continue;
    if (k.startsWith("on")) el.addEventListener(k.slice(2), v);
    else if (k in el && k !== "list") el[k] = v;
    else el.setAttribute(k, v === true ? "" : v);
  }
  el.append(...children.flat(9).filter((c) => c !== null && c !== undefined && c !== false));
  return el;
}

const INLINE = /(`+)([\s\S]+?)\1|\*\*([\s\S]+?)\*\*|(?<![\w*])\*([^\s*][^*\n]*?)\*(?!\w)|!?\[([^\]\n]*)\]\((https?:\/\/[^\s)]+)[^)]*\)|(https?:\/\/[^\s<>)\]]*[^\s<>)\].,;:!?'"`*])/g;

function link(url, text) {
  return h("a", { href: url, target: "_blank", rel: "noreferrer" }, text);
}

export function inline(text) {
  const out = [];
  let at = 0;
  for (const m of text.matchAll(INLINE)) {
    out.push(text.slice(at, m.index));
    if (m[1]) out.push(h("code", {}, m[2].trim()));
    else if (m[3]) out.push(h("strong", {}, inline(m[3])));
    else if (m[4]) out.push(h("em", {}, inline(m[4])));
    else if (m[6]) out.push(link(m[6], m[5] || m[6]));
    else out.push(link(m[7], m[7]));
    at = m.index + m[0].length;
  }
  out.push(text.slice(at));
  return out;
}

const cells = (line) => line.trim().replace(/^\||\|$/g, "").split(/(?<!\\)\|/).map((c) => c.trim());
const ITEM = /^(\s*)([-*+]|\d+[.)])\s+(.*)$/;

function list(lines) {
  // The lines of one list. A line with more space than the first one belongs to the item above it.
  const [, space, sign] = lines[0].match(ITEM);
  const items = [];
  for (const line of lines) {
    const m = line.match(ITEM);
    if (m && m[1].length <= space.length) items.push([m[3]]);
    else items.at(-1).push(line.slice(Math.min(space.length + 2, line.length - line.trimStart().length)));
  }
  const ordered = /\d/.test(sign);
  return h(ordered ? "ol" : "ul", ordered ? { start: parseInt(sign, 10) } : {}, items.map((x) => {
    const box = x[0].match(/^\[([ xX])\] (.*)$/);
    const first = box ? [box[1] === " " ? "☐ " : "☑ ", ...inline(box[2])] : inline(x[0]);
    return h("li", {}, first, x.length > 1 ? markdown(x.slice(1).join("\n")) : null);
  }));
}

export function markdown(text) {
  const lines = text.replace(/\r/g, "").replace(/<!--[\s\S]*?-->/g, "").split("\n");
  const out = [];
  let i = 0;
  const take = (test) => { const start = i; while (i < lines.length && test(lines[i])) i++; return lines.slice(start, i); };
  while (i < lines.length) {
    const line = lines[i];
    const fence = line.match(/^\s*(```+|~~~+)/);
    if (!line.trim()) i++;
    else if (fence) {
      i++;
      const code = take((x) => !x.trim().startsWith(fence[1])).join("\n");
      i++;
      out.push(codeBlock(code));
    } else if (/^#{1,6}\s/.test(line)) {
      const n = line.match(/^#+/)[0].length;
      out.push(h(`h${Math.min(6, n + 2)}`, {}, inline(line.replace(/^#+\s*/, ""))));
      i++;
    } else if (/^\s*([-*_])(\s*\1){2,}\s*$/.test(line)) { out.push(h("hr")); i++; }
    else if (/^\s*>/.test(line)) out.push(h("blockquote", {}, markdown(take((x) => /^\s*>/.test(x)).map((x) => x.replace(/^\s*> ?/, "")).join("\n"))));
    else if (line.includes("|") && /^\s*\|?\s*:?-+:?\s*(\|\s*:?-+:?\s*)*\|?\s*$/.test(lines[i + 1] || "") && lines[i + 1].includes("-")) {
      const [head, , ...rows] = take((x) => x.includes("|"));
      out.push(h("div", { className: "table" }, h("table", {}, h("thead", {}, h("tr", {}, cells(head).map((c) => h("th", {}, inline(c))))),
        h("tbody", {}, rows.map((r) => h("tr", {}, cells(r).map((c) => h("td", {}, inline(c)))))))));
    } else if (ITEM.test(line)) out.push(list(take((x) => ITEM.test(x) || /^\s{2,}\S/.test(x))));
    else {
      const start = i;
      const text = take((x) => x.trim() && (i === start || !(/^\s*(```|~~~|>)|^#{1,6}\s/.test(x) || ITEM.test(x))));
      out.push(h("p", {}, text.flatMap((x, n) => [n ? h("br") : null, inline(x)])));
    }
  }
  return out;
}

export function codeBlock(code) {
  const button = h("button", { type: "button", className: "copy", onclick: async () => {
    await navigator.clipboard.writeText(code);
    button.textContent = "Copied";
    setTimeout(() => { button.textContent = "Copy"; }, 1500);
  } }, "Copy");
  return h("div", { className: "code" }, h("pre", { tabIndex: 0 }, h("code", {}, code)), button);
}
