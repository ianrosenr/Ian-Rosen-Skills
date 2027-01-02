// The window of shipit home. The server has all facts. This file shows them and sends what the owner does.
import { cardBorder, drawList } from "./layout.js";
import { codeBlock, h, inline, markdown } from "./markdown.js";
import * as shells from "./pty.js";
import { setItemOpen } from "./panes.js";
import { takeUsage, usagePanel } from "./usage.js";
import { keeps } from "./details.js";
import { asks, drafts, inSession, waiting, repoRows, working } from "./waiting.js";

const LEAD = "lead";
const $ = (id) => document.getElementById(id);
const s = {
  repos: [], runs: [], chats: new Map(), accounts: {}, root: "", entries: new Map(), coming: new Map(), live: new Map(), drafts: new Map(),
  images: new Map(), limits: {}, // the pasted images that are not sent yet, by chat like the drafts. limits: home/pictures.py
  open: null, // what the pane shows: {card: id}, {chat: id} or {work: {repo, item}}
  work: null, // the elements of the open item that agents work on
  models: {}, // provider -> {list: [{id, real, name}], default}. home/models.py
  chosen: { choice: "auto", now: "", why: "", lead: "", fixed: false }, // choice: "auto" or a provider. now: the provider of a new chat. why: the reason, with "auto". home.py, provider_facts()
  version: { running: "", since: 0, page: "", pending: "", failed: "", waits: [], queues: false }, // home/restart.py, facts()
  view: "lead", provider: "", connected: true, sure: null, changing: false, unread: new Set(), seen: null,
};

async function ask(path, data, headers) {
  const r = await fetch(`/api/${path}`, data ? { method: "POST", headers: { "Content-Type": "application/json", ...headers }, body: JSON.stringify(data) } : undefined);
  const said = await r.json().catch(() => ({ error: "The app does not answer" }));
  if (!r.ok) throw Object.assign(new Error(said.error || "error"), { status: r.status });
  return said;
}

let toastTimer;
function toast(text, time = 6000) {
  $("toast").textContent = text;
  $("toast").classList.add("show");
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => $("toast").classList.remove("show"), time);
}

// Runs an action of a button: one time, and with its error in words.
const act = (work) => async (e) => {
  const button = e?.currentTarget;
  if (button) button.disabled = true;
  try { await work(e); } catch (error) { toast(error.message); }
  if (button) button.disabled = false;
};

const cards = () => s.repos.flatMap((r) => r.cards);
const card = (id) => cards().find((c) => c.id === id);
const sessions = () => s.repos.flatMap((r) => r.session || []);
const waits = () => waiting(cards(), [...s.chats.values()].filter((c) => c.id !== LEAD), s.runs, sessions());
const waitCount = () => waits().reduce((sum, g) => sum + g.items.length, 0);
const run = (repo) => s.runs.find((r) => r.repo === repo && !r.pr);

// ---------------------------------------------------------------- the list on the left

const STATE = { PR: "review the PR", "PR open": "review the PR", "PR, no CI": "review the PR", "PR, CI not done": "review the PR", "PR, CI failed": "a check failed", "PR, conflict": "conflict with main",
  "plan PR": "review the plan", "docs PR": "review the PR", "owner task": "your task", "needs you": "questions for you", andon: "an agent asks you", "approve plan": "read the plan", "not clean": "the review found problems",
  failing: "an agent could not finish", failed: "an error stopped it", paused: "paused", stopped: "stopped", blocked: "blocked", "PR closed": "you closed the PR" };
const CHECK_WORDS = { passed: "checks passed", running: "checks run", failed: "a check failed", none: "no checks" };
const conflictWord = (pr) => pr.conflict === null ? "conflict not known yet" : pr.conflict ? "conflict with main" : "no conflict";

function row(dot, name, word, open, onclick, extra) {
  const inside = [h("span", { className: `dot ${dot}` }), h("span", { className: "name" }, name, h("span", { className: "word" }, word)), extra];
  return onclick ? h("button", { type: "button", className: "row", "aria-current": open ? "true" : undefined, onclick }, inside) : h("div", { className: "row" }, inside);
}

function group(title, rows, empty) {
  return rows.length || empty ? h("section", { className: "group" }, h("h2", {}, title), rows.length ? rows : h("p", { className: "empty" }, empty)) : null;
}

function drawRail() {
  const count = waitCount(), rows = (g) => s.repos.flatMap((r) => r.rows.filter((x) => x.group === g).map((x) => ({ ...x, repo: r.name, hold: run(r.name) ? "starts now" : r.hold })));
  const chats = [...s.chats.values()].filter((c) => c.id !== LEAD).sort((a, b) => b.at - a.at);
  const itemRow = (repo, item, name, word) => row("works", name, word, s.open?.work?.repo === repo && s.open.work.item === item, () => openPane({ work: { repo, item } }));
  const works = (c) => c.busy && !asks(c); // a chat that asks something waits for the owner
  const holdOf = (c) => s.repos.find((r) => r.name === c.repo)?.held?.[c.id];
  const chatRow = (c) => row(asks(c) ? "you" : c.busy ? "works" : "", c.title, holdOf(c) ? `${asks(c) ? "asks you · " : ""}On hold: ${holdOf(c).reason} · ${c.repo}` : asks(c) ? `asks you · ${c.repo}` : c.busy ? c.builds || `chat · ${c.repo}` : s.unread.has(c.id) ? "new message" : s.accounts[c.provider]?.name || c.provider, s.open?.chat === c.id, () => openPane({ chat: c.id }));
  const cardRow = (c, chat, part, why) => {
    const state = c.state === "needs you" && !c.questions ? "needs you" : STATE[c.state] || c.state;
    const hold = c.held ? `On hold: ${c.held.reason}` : "";
    const words = part === "Working" ? [hold || why || "an agent works on the PR"]
      : (part === "PRs" || part === "Drafts") && c.pr ? [CHECK_WORDS[c.pr.checks], conflictWord(c.pr)]
        : [`${chat || c.conflict?.kind === "question" ? "asks you · " : ""}${why || state}`, hold];
    const by = part === "Working" && chat && chat.title !== c.name && `the chat “${chat.title}” works on it`; // also a chat of another branch
    const dot = part === "Working" ? (hold && !chat?.busy ? "" : "works") : part === "Drafts" ? "" : "you";
    return row(dot, c.name, [c.order, by, ...(part === "Working" && chat?.builds && !hold ? [chat.builds] : [...(by && !why && !hold ? [] : words), c.repo])].filter(Boolean).join(" · "), s.open?.card === c.id, () => openPane({ card: c.id, chat: chat?.id }));
  };
  // A row of "Grill", "Architecture" or "Ready checks". No chat yet -> it has the check mark.
  const sessionRow = (i) => {
    const { repo, n, title, chat } = i.session, state = !chat ? "not started" : i.chat && asks(i.chat) ? "asks you" : i.chat?.busy ? "works" : "open";
    const el = row(i.chat?.busy && !asks(i.chat) ? "works" : "you", title, `${state} · chunk ${n} · ${repo}`, chat && s.open?.chat === chat, chat ? () => openPane({ chat }) : null);
    const what = `${title} in ${repo}`;
    return chat ? el : h("div", { className: "start" }, el, h("button", { type: "button", className: "btn small", "data-key": `start ${what}`, title: "Start the session", "aria-label": `Start the session: ${what}`, onclick: act(() => startSession(i.session)) }, "✓"));
  };
  const now = working(cards(), chats, s.runs, sessions()), shows = repoRows(cards(), chats, s.runs), hidden = inSession(sessions());
  const parts = waits().map((g) => h("section", { className: "part" }, h("h3", {}, `${g.title} (${g.items.length})`), g.items.map((i) => i.session ? sessionRow(i) : i.card ? cardRow(i.card, i.chat, g.title, i.why) : chatRow(i.chat))));
  const focus = document.activeElement?.dataset?.key;
  providerPart.draw(); // first: drawList restores the scroll positions of the full content
  drawList([
    liveSince(),
    shells.count() && shells.hidden() ? h("div", { className: "new-term" }, h("button", { type: "button", className: "btn small", onclick: act(shells.reveal) }, `Show terminals (${shells.count()})`)) : null,
    usagePanel, // the same element each time
    providerPart.el,
    ...[
      group(count ? `Waiting on you (${count})` : "Waiting on you", parts, "Nothing waits for you."),
      group("Working", [...rows("works").filter((x) => shows.item(x.repo, x.item)).map((x) => itemRow(x.repo, x.item, x.name, `${x.held ? `On hold: ${x.held.reason}` : x.word} · ${x.repo}`)), ...s.runs.filter((r) => r.pr && shows.run(r)).map((r) => itemRow(r.repo, `pr-${r.pr}`, `Your comments on PR ${r.pr}`, r.repo)), ...now.rows.map((i) => cardRow(i.card, i.chat, "Working", i.why)), ...now.others.map(chatRow)]),
      group("Drafts", drafts(cards(), chats, s.runs).map((i) => cardRow(i.card, undefined, "Drafts"))),
      group("Can start", rows("next").map((x) => row("", x.name, `${x.hold || "starts by itself"} · ${x.repo}`))),
      group("Starts after a merge", rows("waits").map((x) => row("", x.name, x.repo))),
      group("Chats", chats.filter((c) => !works(c) && !asks(c) && !hidden.has(c.id)).map(chatRow)),
      group("Repos", [...s.repos.map((r) => h("div", { className: "repo" }, h("span", {}, r.name),
        h("button", { type: "button", className: "btn small plain", title: `New chat about ${r.name}`, onclick: act(async () => openPane({ chat: (await ask("new", { repo: r.name, provider: s.provider })).chat })) }, "Chat"),
        r.only_look ? null : !r.plan ? (r.stopped ? h("button", { type: "button", className: "btn small", title: `Correct the conflicts and failed checks of the PRs of ${r.name} again`, onclick: act(async () => { await ask("run", { repo: r.name }); toast(`The app corrects the conflicts and failed checks of the PRs of ${r.name} again.`); }) }, "Start") : null) : r.running ? h("button", { type: "button", className: "btn small", onclick: act(async () => { await ask("stop_run", { repo: r.name }); toast("No new agent starts. The agents that run come to their end."); }) }, "Stop")
          : h("button", { type: "button", className: "btn small", disabled: Boolean(run(r.name)), onclick: act(async () => { await ask("run", { repo: r.name }); toast(`shipit starts in ${r.name}. Its items show here in some minutes.`); }) }, run(r.name) ? "Starts…" : "Build"),
        r.only_look || r.running || r.stopped || run(r.name) ? null : h("button", { type: "button", className: "btn small", title: `Start nothing by itself in ${r.name}, and correct no conflict and no failed check of a PR`, onclick: act(async () => { await ask("stop_run", { repo: r.name }); toast(`The app starts nothing by itself in ${r.name}, and corrects no conflict and no failed check of a PR. ${r.plan ? "Build" : "Start"} turns it on again.`); }) }, "Stop"))),
        s.repos.length ? null : h("p", { className: "empty" }, `No git repo is in ${s.root}, and repos.txt names no other one.`),
        h("div", { className: "repo" }, h("button", { type: "button", className: "btn small", onclick: act(addRepo) }, "Add repo"))]),
      group("Done in the last run", rows("done").map((x) => row("done", x.name, x.repo))),
      group("Checked off by you", s.repos.flatMap((r) => r.checked).map((c) => row("done", c.name, "put it back", false, act(async () => { await ask("not_done", { card: c.id }); await openPane({ card: c.id }); })))),
      foot(),
    ],
  ].filter(Boolean));
  if (focus) document.querySelector(`[data-key="${CSS.escape(focus)}"]`)?.focus();
  document.title = count ? `(${count}) shipit home` : "shipit home";
}

async function addRepo() {
  const folder = prompt("Folder of the repo, for example ~/Projects/my-app");
  if (folder?.trim()) toast(`${(await ask("add_repo", { folder })).repo} is on the list now.`);
}

// Who runs all new chats and builds: the app selects it ("auto"), or one provider. The same elements stay, so an open list stays open.
const providerPart = (() => {
  const select = h("select", { "aria-label": "Provider of new chats and new builds", onchange: act(async () => {
    const name = s.accounts[select.value]?.name || select.value;
    try { await ask("provider", { provider: select.value }); toast(select.value === "auto" ? "The app selects the provider of new chats and new builds now." : `New chats and new builds use ${name} now.`); } finally { draw(); }
  }) });
  const what = h("p", { className: "empty" }), help = h("div", {});
  let drawn;
  const draw = () => {
    const { choice, now, why, lead, fixed } = s.chosen, a = s.accounts[now] || {}, auto = choice === "auto", name = (id) => s.accounts[id]?.name || id;
    const options = [["auto", "Automatic", false]].concat(Object.entries(s.accounts).map(([id, x]) => [id, `${x.name}${x.installed === false ? " (not installed)" : x.signed_in === false ? " (signed out)" : ""}`, x.installed === false && id !== choice]));
    if (drawn !== JSON.stringify(options)) {
      drawn = JSON.stringify(options);
      select.replaceChildren(...options.map(([value, text, disabled]) => h("option", { value, disabled }, text)));
    }
    if (select.value !== choice) select.value = choice;
    select.disabled = fixed;
    what.textContent = fixed ? "IRS_PROVIDER is set for this app, so you cannot change it here." : auto ? `Now: ${name(now)} runs each new chat and each new build${why ? `, because ${why}` : ""}. The app selects it: the first provider, and the next one from 90 % of a usage limit. An open chat keeps its provider until that provider is full.`
      : "For each new chat and each new build. An open chat keeps its provider.";
    help.replaceChildren(...[
      a.installed === false ? h("p", { className: "bad" }, `${a.name} is not installed on this Mac. Select another provider.`) : null,
      a.installed && a.signed_in === false ? h("div", { className: "repo" }, h("span", { className: "bad" }, `${a.name} is signed out`), signIn(now)) : null,
      lead && lead !== now ? h("p", { className: "empty" }, auto ? `The lead agent stays on ${name(lead)} until ${name(lead)} is full.` : `The lead agent works with ${name(lead)} now. It changes when it stops.`) : null].filter(Boolean));
  };
  return { el: h("section", { className: "group provider" }, h("h2", {}, "Provider"), h("label", { className: "repo" }, h("span", {}, "Agents run on"), select), what, help), draw };
})();

function foot() {
  return h("div", { className: "foot" },
    Object.entries(s.accounts).map(([id, a]) => h("div", {}, h("div", { className: "repo" },
      h("span", {}, `${a.name}: `, a.installed === undefined ? "…" : !a.installed ? "not installed" : a.signed_in ? `signed in${a.plan ? ` (${a.plan})` : ""}` : a.signed_in === null ? "not known" : "signed out"),
      a.installed && a.signed_in === false ? signIn(id) : null), loginHelp(id))),
    "Notification" in window && Notification.permission === "default" ? h("button", { type: "button", className: "btn small", onclick: act(async () => { await Notification.requestPermission(); drawRail(); }) }, "Notify me when something waits") : null,
    versionLines(),
    s.connected ? null : h("p", { className: "bad" }, inline("The app does not answer. It starts again by itself. Not after one minute? Run `irs home` in a terminal.")));
}

// The owner compares this time with the merge time of a PR.
function liveSince() {
  const at = s.version.since;
  return at ? h("p", { className: "version live" }, `Live since ${new Date(at * 1000).toLocaleString("en-US", { month: "short", day: "numeric", hour: "numeric", minute: "2-digit" })}`) : null;
}

function versionLines() {
  const v = s.version;
  return h("div", { className: "version" }, v.running ? h("p", {}, `Version ${v.running}`) : null,
    v.pending && v.waits.length ? h("div", {}, h("p", {}, `The new version ${v.pending} waits for:`), h("ul", {}, v.waits.map((x) => h("li", {}, x)))) : v.pending ? h("p", {}, `The new version ${v.pending} starts now.`) : null,
    v.failed ? h("p", { className: "bad" }, `The new version ${v.failed} does not start. The app stays on this one.`) : null);
}

// The files of the page can be new after a restart of the app. The page then loads them, and keeps the typed text.
function takeVersion(version) {
  s.version = version;
  if (version.page && s.page && version.page !== s.page) {
    sessionStorage.setItem("drafts", JSON.stringify([...s.drafts]));
    location.reload();
  }
  s.page = version.page || s.page;
  drawRail();
  Array.from(views.keys()).forEach(drawChat);
}

const signIn = (id) => h("button", { type: "button", className: "btn small", disabled: Boolean(s.accounts[id]?.login?.running), onclick: act(() => ask("login", { provider: id })) }, s.accounts[id]?.login?.running ? "Look at your browser" : "Sign in");

function loginHelp(id) {
  const login = s.accounts[id]?.login;
  if (!login) return null;
  if (!login.running) return login.error ? h("p", { className: "bad" }, login.error) : null;
  if (!login.link) return null;
  const code = h("input", { type: "text", "aria-label": "Code from the browser", placeholder: "Code, only if the browser shows one", autocomplete: "off" });
  return h("div", { className: "change" }, h("p", {}, "No browser opened? ", h("a", { href: login.link, target: "_blank", rel: "noreferrer" }, "Open the sign-in page")),
    id === "claude" ? h("form", { onsubmit: act(async (e) => { e.preventDefault(); if (code.value.trim()) await ask("code", { provider: id, code: code.value }); }) }, code) : null);
}

// ---------------------------------------------------------------- one chat

const hello = () => h("div", { className: "hello" }, h("p", {}, "Ask what happens in your repos, or say what shipit must do."),
  ["What waits for me, and what do I do first?", "What can shipit build now?"].map((x) => h("button", { type: "button", className: "btn", onclick: act(() => send(LEAD, x)) }, x)));

function pictures(e, chat) {
  // The same elements stay, so an image does not load again at each draw.
  if (!e.images) return null;
  return e.shown ??= h("div", { className: "images" }, e.images.map((name) => {
    const src = `/api/image?${new URLSearchParams({ chat, name })}`;
    const link = h("a", { href: src, target: "_blank", rel: "noreferrer" }, h("img", { alt: "Image in the message", onerror: () => link.replaceWith(h("span", { className: "empty" }, "This image is deleted")), src }));
    return link;
  }));
}

function entry(e, chat) {
  if (e.role === "sign_in") return h("div", { className: "msg note" }, h("p", {}, `${s.accounts[e.text]?.name || e.text} is signed out. Sign in, then send your message again.`), signIn(e.text));
  if (e.role === "compact") {
    const [line, ...summary] = e.text.split("\n\n"), text = `${clock(e.at)} · ${line}`;
    return h("div", { className: "msg event" }, summary.length ? h("details", { className: "steps" }, h("summary", {}, text), h("div", { className: "body" }, markdown(summary.join("\n\n")))) : h("p", {}, text));
  }
  if (e.role === "event") return h("div", { className: "msg event" }, markdown(e.text.replace(/^\[shipit\] /, "")));
  if (e.role === "chat") return h("div", { className: "msg event chat" }, h("button", { type: "button", className: "btn small", title: "Open this chat", onclick: act(() => s.chats.has(e.from_chat) ? openPane({ chat: e.from_chat }) : toast("This chat is not there any more.")) }, `From the chat “${e.title}”`), h("p", {}, e.text));
  if (e.role === "lead") return h("div", { className: "msg owner" }, h("p", { className: "from" }, "From the lead agent"), markdown(e.text));
  return h("div", { className: `msg ${e.role}` }, pictures(e, chat), e.role === "note" ? h("p", {}, e.text) : markdown(e.text));
}

function history(chat) {
  // Tool lines that follow each other become one closed line. The same elements stay at each draw, so an open line stays open.
  const out = [];
  let tools = [];
  const flush = () => {
    if (tools.length) {
      const el = tools[0].el ??= h("details", { className: "steps" }, h("summary"));
      const added = tools.slice(el.children.length - 1); // the first child is the summary
      if (added.length) {
        el.append(...added.map((t) => h("p", {}, t.text)));
        el.firstChild.textContent = `${tools.length} step${tools.length === 1 ? "" : "s"}: ${tools.at(-1).text.slice(0, 90)}`;
      }
      out.push(el);
    }
    tools = [];
  };
  const queued = new Set(s.chats.get(chat)?.queued);
  for (const e of s.entries.get(chat) || []) {
    if (e.role === "tool") tools.push(e);
    else {
      flush();
      const el = e.role === "sign_in" ? entry(e, chat) : e.el ??= entry(e, chat); // sign_in changes with the login
      el.classList.toggle("queued", queued.has(e.id));
      out.push(el);
    }
  }
  flush();
  return out;
}

function askForm(chat, a, reply = (r) => ask("answer", { chat, ask: a.id, reply: r })) {
  if (a.kind === "permission") {
    return h("div", { className: "ask", role: "group", "aria-label": a.title }, h("strong", {}, a.title), a.why ? h("p", {}, a.why) : null, a.text ? codeBlock(a.text) : null,
      h("div", { className: "actions" }, h("button", { type: "button", className: "btn main", onclick: act(() => reply({ allow: true })) }, "Allow one time"), h("button", { type: "button", className: "btn", onclick: act(() => reply({ allow: false })) }, "Do not allow")));
  }
  const fields = a.questions.map((q, n) => {
    const name = `${a.id}-${n}`, type = q.many ? "checkbox" : "radio";
    const other = h("input", { type: "text", placeholder: "Something else", "aria-label": "Something else", oninput: () => { pick.checked = Boolean(other.value.trim()); } });
    const pick = h("input", { type, name, value: "" });
    const set = h("fieldset", {}, h("legend", {}, inline(q.question)),
      q.options.map((o) => h("label", {}, h("input", { type, name, value: o.label }), h("span", {}, inline(o.label), o.description ? h("small", {}, inline(o.description)) : null))),
      h("label", {}, pick, other));
    return { q, set, value: () => [...set.querySelectorAll("input:checked")].map((x) => x === pick ? other.value.trim() : x.value).filter(Boolean).join(", ") };
  });
  return h("form", { className: "ask", onsubmit: async (e) => {
    e.preventDefault();
    const answers = Object.fromEntries(fields.map((f) => [f.q.id, f.value()]));
    if (Object.values(answers).some((x) => !x)) return toast("Answer each question first.");
    try { await reply({ answers }); } catch (error) { toast(error.message); }
  } }, fields.map((f) => f.set), h("div", { className: "actions" }, h("button", { className: "btn main" }, "Send answers")));
}

// The program and the model of a chat, always in its top bar. The select is also the way to change the model.
const nameOf = (provider, id) => { const { list = [] } = s.models[provider] || {}; return (list.find((m) => m.id === id) || list.find((m) => m.real === id))?.name || id || "its own model"; };

function modelRow(chat) {
  const when = h("optgroup"), note = h("span", { role: "status" }), who = h("span", {});
  const select = h("select", { "aria-label": "Model of this chat", onchange: act(async () => { try { await ask("model", { chat, model: select.value }); } finally { draw(); } }) }, when);
  let drawn;
  const draw = () => {
    const c = s.chats.get(chat);
    if (!c) return;
    const { provider } = c, { list = [] } = s.models[provider] || {}; // a chat can move to another provider
    who.textContent = `${s.accounts[provider]?.name || provider} ·`;
    const now = c.model || c.default, real = list.find((m) => m.id === now)?.real || now;
    const options = [["", `${nameOf(provider, c.default)} (default)`], ...list.filter((m) => m.id !== c.default || m.id === c.model).map((m) => [m.id, m.name])];
    if (!options.some(([id]) => id === c.model)) options.push([c.model, c.model]);
    if (drawn !== JSON.stringify(options)) { // the same options stay, so an open list stays open
      drawn = JSON.stringify(options);
      when.replaceChildren(...options.map(([value, text]) => h("option", { value }, text)));
    }
    if (select.value !== c.model) select.value = c.model;
    const start = !c.busy ? "with your next message" : provider === "codex" ? "after this turn" : "at its next step";
    when.label = `A new model starts ${start}`;
    note.textContent = c.uses && c.uses === real ? "in use" : c.uses ? `${nameOf(provider, c.uses)} is in use${c.late ? `, the new model starts ${start}` : ""}` : c.busy ? "selected, no answer yet" : `selected, starts ${start}`;
  };
  return { el: h("div", { className: "with" }, who, select, note), draw };
}

const mb = (bytes) => `${bytes / 1e6} MB`;

function addImages(key, files) {
  const { types, one, all, many } = s.limits, list = s.images.get(key) || [];
  s.images.set(key, list);
  for (const file of files) {
    const problem = !types.includes(file.type) ? "This file type does not work in a chat. Paste a PNG, JPEG, GIF or WebP image."
      : file.size > one ? `This image is too large: ${mb(Math.ceil(file.size / 1e5) * 1e5)}. The limit is ${mb(one)}. Take a screenshot of a smaller part.`
        : list.length >= many ? `A message can have at most ${many} images.`
          : list.reduce((sum, x) => sum + x.size, file.size) > all ? `The images of one message can have at most ${mb(all)}. Send this one in the next message.` : "";
    if (problem) { toast(problem); continue; }
    const image = { size: file.size, url: "" }, reader = new FileReader();
    image.ready = new Promise((done) => { reader.onloadend = done; }).then(() => {
      if (reader.error) { dropImage(key, image); throw new Error("The browser cannot read this image. Paste it again."); }
      image.url = reader.result; // a data: address. The Content-Security-Policy does not allow blob:
      drawImages(key);
    });
    image.ready.catch((error) => toast(error.message));
    reader.readAsDataURL(file);
    list.push(image);
  }
}

function dropImage(key, image) {
  s.images.set(key, (s.images.get(key) || []).filter((x) => x !== image));
  drawImages(key);
}

function drawImages(key) {
  for (const v of views.values()) {
    if (v.key !== key) continue;
    const list = (s.images.get(key) || []).filter((x) => x.url);
    v.strip.hidden = !list.length;
    v.strip.replaceChildren(...list.map((x, n) => h("div", { className: "thumb" }, h("img", { src: x.url, alt: `Image ${n + 1}, not sent yet` }),
      h("button", { type: "button", title: "Remove this image", "aria-label": `Remove image ${n + 1}`, onclick: () => { dropImage(key, x); v.box.focus(); } }, "×"))));
  }
}

// The repo of what is open on the right, for a new terminal. None: the app takes the projects folder.
function openRepo() {
  const o = s.open, name = o?.work?.repo || card(o?.card)?.repo || s.chats.get(o?.chat)?.repo;
  return s.repos.some((r) => r.name === name) ? name : "";
}

const terminalButton = (className = "btn") => h("button", { type: "button", className, title: "Open a new terminal", onclick: act(() => shells.open(openRepo())) }, "Terminal");

const views = new Map(); // where -> {chat, log, inner, box, ...}: the elements of the chat that is on the screen

// The controls of a chat in the top bar: its model and Compact. The same ones stay while the same chat is on the screen,
// so an open model list and the focus stay when the window draws again.
function chatBar(where, chat) {
  if (!chat) return null;
  const old = views.get(where);
  if (old?.chat === chat && old.bar && (old.bar.model || !s.chats.has(chat))) return old.bar;
  // No act() here: it turns the button on again before the compaction ends.
  const compact = h("button", { type: "button", className: "btn small", title: "Make the context of this agent smaller: a summary replaces the old conversation. You still see all messages. While the agent works, it waits for a pause", onclick: () => { ask("compact", { chat }).catch((e) => toast(e.message)); } }, "Compact");
  const why = h("span", { className: "why", role: "status" }), model = s.chats.has(chat) ? modelRow(chat) : null;
  return { el: h("span", { className: "slot" }, model?.el), model, compact, why };
}

// A top bar: the title, the model of the chat, the buttons with Compact first. The element stays in the page. Only what is new changes.
function headBar() {
  const title = h("div"), chat = h("span", { className: "slot" }), buttons = h("span", { className: "slot" });
  const compact = h("span", { className: "slot" }), status = h("span", { className: "slot" });
  const el = h("header", { className: "head" }, title, h("span", { className: "tools" }, chat, h("span", { className: "buttons" }, compact, buttons)), status);
  const put = (slot, child) => { if (slot.firstChild !== (child || null)) slot.replaceChildren(...(child ? [child] : [])); };
  return { el, draw: (titles, ...list) => { title.replaceChildren(...titles); buttons.replaceChildren(...list.filter(Boolean).flat()); },
    controls: (bar) => { put(chat, bar?.el); put(compact, bar?.compact); put(status, bar?.why); } };
}

function chatView(where, chat, label, first) {
  // first: makes the chat when the owner sends the first message. Then `chat` is null.
  const inner = h("div", { "aria-live": "polite", "aria-relevant": "additions" }), log = h("div", { className: "log", tabIndex: 0, role: "log", "aria-label": label }, inner);
  const key = chat || s.open?.card || where; // an item with no chat yet has its own draft too
  const box = h("textarea", { rows: 1, placeholder: label, "aria-label": label, value: s.drafts.get(key) || "", oninput: () => s.drafts.set(key, box.value),
    onpaste: (e) => {
      const files = [...e.clipboardData.files], has = (type) => e.clipboardData.getData(type);
      if (!files.length || (has("text/plain") && has("text/html"))) return; // a copy from Excel or Word has its text and a picture of it: the text goes in the box
      e.preventDefault();
      addImages(key, files);
    },
    onkeydown: (e) => { if (e.key === "Enter" && !e.shiftKey && !e.isComposing) { e.preventDefault(); form.requestSubmit(); } } });
  const strip = h("div", { className: "images", hidden: true });
  const stop = h("button", { type: "button", className: "btn", onclick: act(() => ask("interrupt", { chat: view.chat })) }, "Stop");
  const form = h("form", { onsubmit: async (e) => {
    e.preventDefault();
    const text = box.value.trim(), images = s.images.get(key) || [];
    if (!text && !images.length) return;
    box.value = "";
    s.drafts.delete(key);
    s.images.delete(key);
    drawImages(key);
    try {
      await Promise.all(images.map((x) => x.ready));
      const id = view.chat || await first();
      await send(id, text, images.map((x) => x.url.split(",")[1]));
      if (!view.chat) openPane({ ...s.open, chat: id });
    } catch (error) {
      box.value = text;
      s.drafts.set(key, text);
      s.images.set(key, [...images.filter((x) => x.url), ...(s.images.get(key) || [])]);
      drawImages(key);
      toast(error.message);
    }
  } }, strip, box, stop, h("button", { className: "btn main" }, "Send"));
  const live = h("div", { className: "msg agent" }), works = h("div", { className: "works-line" }, h("span", { className: "dot works" }), h("span", {}, "Working…"));
  const bar = chatBar(where, chat);
  const view = { chat, key, log, inner, box, strip, stop, live, works, bar, asks: new Map() };
  views.set(where, view);
  drawImages(key);
  return [log, h("div", { className: "write" }, form)];
}

function nearEnd(log) { return log.scrollHeight - log.scrollTop - log.clientHeight < 80; }

function drawChat(where) {
  const v = views.get(where);
  if (!v) return;
  const about = s.chats.get(v.chat), end = nearEnd(v.log) || !v.drawn, top = v.log.scrollTop, text = s.live.get(v.chat) || "";
  const list = history(v.chat);
  for (const id of v.asks.keys()) if (!about?.asks.some((a) => a.id === id)) v.asks.delete(id);
  for (const a of about?.asks || []) if (!v.asks.has(a.id)) v.asks.set(a.id, askForm(v.chat, a)); // the same element stays, so a half answer stays
  v.live.replaceChildren(...(text ? markdown(text) : []));
  const forms = [...v.asks.values()], had = forms.some((f) => f.contains(document.activeElement)) ? document.activeElement : null;
  const now = [...(list.length || text ? list : [v.chat === LEAD ? hello() : h("p", { className: "empty" }, "Ask about it, or say what must change.")]), ...(text ? [v.live] : []), ...forms, ...(about?.busy && !text && !forms.length ? [v.works] : [])];
  now.forEach((el, n) => { if (v.inner.childNodes[n] !== el) v.inner.insertBefore(el, v.inner.childNodes[n] || null); }); // the others do not move, so a selected text stays
  while (v.inner.childNodes.length > now.length) v.inner.lastChild.remove();
  v.works.lastChild.textContent = about?.compacts ? "Compacts the chat… A message that you send now waits for the end." : about?.builds || "Working…";
  had?.focus();
  v.stop.hidden = !about?.busy && !about?.waits && !about?.compact_queued;
  if (v.bar) {
    v.bar.model?.draw();
    v.bar.compact.disabled = Boolean(about?.compacts || s.version.queues);
    v.bar.why.textContent = about?.compacts ? "Compacts now" : s.version.queues ? "A new version waits to start" : about?.compact_queued ? "Compact is queued: it starts at the next pause" : "";
  }
  v.log.scrollTop = end ? v.log.scrollHeight : top; // the owner reads an older message -> it does not move
  v.drawn = true;
}

async function send(chat, text, images = []) {
  await ask("send", { chat, text, images });
  for (const v of views.values()) if (v.chat === chat) v.log.scrollTop = v.log.scrollHeight;
}

async function load(chat) {
  if (!chat || s.entries.has(chat)) return;
  const came = s.coming.get(chat) || []; // the messages that come before the answer. The answer can have some of them
  s.coming.set(chat, came);
  const { entries } = await ask(`chat?id=${encodeURIComponent(chat)}`);
  if (s.coming.get(chat) !== came) return load(chat); // start() or another call ended this wait: this answer can be old
  if (!s.entries.has(chat)) { // not cleared, and not loaded by another call, in the meantime
    const has = new Set(entries.map((e) => e.id));
    s.entries.set(chat, entries.concat(came.filter((e) => !has.has(e.id))));
  }
  s.coming.delete(chat);
}

const leadHead = headBar(), paneHead = headBar();
function drawLeadHead() {
  leadHead.draw([h("h1", {}, "Lead agent"), h("p", {}, "Sees all your repos. Always here.")],
    twoSteps("clear", "Clear context", "Yes, clear it", async () => { await ask("clear", {}); views.get("lead").box.focus(); }, { className: "btn small", title: "The lead agent forgets this conversation. The old messages stay in a file on this Mac" }),
    terminalButton("btn small"));
}

function drawLead() {
  $("lead").replaceChildren(leadHead.el, ...chatView("lead", LEAD, "Talk to the lead agent"));
  leadHead.controls(views.get("lead").bar);
  drawChat("lead");
}

// ---------------------------------------------------------------- the item on the right

const CHECKS = { passed: ["Checks passed", "good"], running: ["Checks run now", "warn"], failed: ["A check failed", "bad"], none: ["No checks in this repo", "warn"] };

function twoSteps(key, text, sure, work, props = {}) {
  // The first press asks. The second press does it.
  if (s.sure !== key) return h("button", { type: "button", className: "btn main", ...props, onclick: () => { s.sure = key; drawPane(); document.querySelector(".sure")?.focus(); } }, text);
  return [h("button", { type: "button", className: "btn sure", onclick: act(async () => { await work(); s.sure = null; drawPane(); }) }, sure), h("button", { type: "button", className: "btn plain", onclick: () => { s.sure = null; drawPane(); } }, "Cancel")];
}

function prCard(c) {
  const pr = c.pr, repo = c.url.split("/")[4];
  const [checks, style] = !pr ? ["Asks GitHub…", ""] : pr.checks === "none" && pr.stuck !== undefined ? ["No checks", "warn"] : CHECKS[pr.checks]; // a draft of shipit in a repo with CI
  const stuck = !c.works && c.conflict?.kind !== "later" && !["later", "wait"].includes(c.checkfix?.kind) && pr?.draft && pr.stuck; // no agent comes for it
  const words = h("textarea", { "aria-label": "What must change", placeholder: "What must change, and where?", value: s.drafts.get(`change ${c.id}`) || "", oninput: () => s.drafts.set(`change ${c.id}`, words.value) });
  return [
    holdPart(c),
    stuck ? h("p", {}, h("strong", { className: "warn" }, "Stuck draft: "), inline(`${stuck}. `), h("a", { href: c.url, target: "_blank", rel: "noreferrer" }, "Open the PR")) : null,
    c.conflict ? conflictPart(c) : null,
    c.checkfix ? checkPart(c) : null,
    h("div", { className: "facts" }, h("span", {}, `${repo} #${c.url.split("/").at(-1)}`), h("span", { className: style }, checks), pr ? h("span", {}, `${pr.files} files, +${pr.added} −${pr.removed} lines`) : null, pr?.conflict ? h("span", { className: "bad" }, "Conflict with main") : null, pr?.draft ? h("span", { className: "warn" }, "Draft: it cannot merge yet") : null),
    c.check ? h("p", {}, h("strong", {}, "Look at: "), inline(c.check)) : null,
    c.corrected ? h("p", {}, h("strong", {}, "An agent corrected a conflict with main in: "), c.corrected.files.join(", "), `. No reviewer read ${c.corrected.code.length ? `the result, and it changed code: ${c.corrected.code.join(", ")}` : "the result"}. A comment on the PR says what it did.`) : null,
    c.fixed ? h("p", {}, h("strong", {}, "An agent corrected a failed check in: "), c.fixed.files.join(", "), `. No reviewer read ${c.fixed.code.length ? `the result, and it changed code: ${c.fixed.code.join(", ")}` : "the result"}. A comment on the PR says what it did.`) : null,
    c.test ? h("div", {}, h("p", {}, "Test it first, in a terminal:"), codeBlock(`cd ${s.repos.find((r) => r.name === c.repo).folder} && ${c.test}`)) : null,
    h("div", { className: "actions" },
      c.held ? null : twoSteps(`merge ${c.id}`, "Merge", pr?.checks === "passed" ? `Yes, merge #${pr?.number}` : `Merge #${pr?.number} with no passed checks`, async () => { await ask("merge", { card: c.id, sha: pr.sha }); toast(`PR ${pr.number} is merged.`); }, { disabled: !pr || pr.conflict || pr.draft }),
      h("a", { className: "btn", href: `${c.url}/files`, target: "_blank", rel: "noreferrer" }, "Read the code"),
      pr && !pr.agents ? null : h("button", { type: "button", className: "btn", "aria-expanded": String(s.changing), onclick: () => { s.changing = !s.changing; drawPane(); document.querySelector(".change textarea")?.focus(); } }, "Ask for a change")),
    pr && !pr.agents ? h("p", { className: "empty" }, "You want a change? Write it in the chat below.") : null,
    s.changing ? h("div", { className: "change" }, words, h("p", { className: "empty" }, "This goes on the PR on GitHub. Then the agents of shipit correct it and review it again."),
      h("div", { className: "actions" }, h("button", { type: "button", className: "btn main", onclick: act(async () => { await ask("change", { card: c.id, text: words.value }); s.drafts.delete(`change ${c.id}`); s.changing = false; toast("The agents start to correct the PR."); drawPane(); }) }, "Send to the agents"))) : null,
    pr?.body ? h("details", { className: "pr" }, h("summary", {}, "What the PR says"), h("div", { className: "body" }, markdown(pr.body))) : null,
  ];
}

function holdPart(c) {
  if (!c.held) return null;
  return h("div", {}, h("p", {}, h("strong", { className: "warn" }, "On hold: "), inline(c.held.reason)),
    c.held.after ? h("p", { className: "empty" }, "It ends by itself after this PR is merged: ", h("a", { href: /^https:/.test(c.held.after) ? c.held.after : undefined, target: "_blank", rel: "noreferrer" }, c.held.after)) : null,
    h("div", { className: "actions" }, h("button", { type: "button", className: "btn", onclick: act(async () => { await ask("release", { card: c.id }); toast("The hold ended."); }) }, "End the hold")));
}

function conflictPart(c) {
  // The app corrects a conflict by itself, so the owner sees this only when it cannot.
  const { kind, text, options } = c.conflict, send = (answer) => ask("conflict", { card: c.id, answer });
  if (kind === "question") return askForm(null, { id: `conflict ${c.id}`, kind: "questions", questions: [{ id: "answer", question: text, options }] }, async (r) => { await send(r.answers.answer); toast("An agent corrects the conflict with your answer."); });
  return h("div", {}, h("p", {}, h("strong", {}, kind === "failed" ? "An agent could not correct the conflict with main: " : "Conflict with main. "), inline(text)),
    kind === "failed" ? h("div", { className: "actions" }, h("button", { type: "button", className: "btn", onclick: act(async () => { await send(""); toast("An agent tries it again."); }) }, "Try again")) : null);
}

function checkPart(c) {
  // The app corrects a failed check by itself, so the owner sees this only when it cannot.
  const { kind, text } = c.checkfix;
  return h("div", {}, h("p", {}, h("strong", {}, kind === "failed" ? "An agent could not correct the failed check: " : "A check failed. "), inline(text)),
    kind === "failed" ? h("div", { className: "actions" }, h("button", { type: "button", className: "btn", onclick: act(async () => { await ask("fix", { card: c.id }); toast("An agent tries it again."); }) }, "Try again")) : null);
}

function orderPart(c) {
  return h("p", {}, h("strong", {}, "Merge ", c.first.map((x, i) => [i ? " and " : "", h("a", { href: x.url, target: "_blank", rel: "noreferrer" }, x.label)]), " first."));
}

function taskCard(c) {
  const g = c.guide;
  if (!g) return [h("p", {}, "Only you can do this. shipit has not written its steps yet. Ask in the chat below: the agent goes through it with you.")];
  return [h("p", {}, inline(g.why)), h("div", { className: "facts" }, g.time ? h("span", {}, "Time: ", inline(g.time)) : null, g.cost ? h("span", {}, "Cost: ", inline(g.cost)) : null),
    h("details", { className: "pr", open: !s.open.chat }, h("summary", {}, `The ${g.steps.length} steps`), h("div", { className: "body" }, h("ol", { className: "guide" }, g.steps.map((x) => h("li", {}, h("div", {}, markdown(x.do)),
      x.link ? h("p", {}, h("a", { href: /^https?:/.test(x.link) ? x.link : undefined, target: "_blank", rel: "noreferrer" }, x.link)) : null, x.commands.map(codeBlock), x.see ? h("p", { className: "empty" }, "You see: ", inline(x.see)) : null))),
      h("p", {}, `Last step: press Done at the top. The app checks ${c.item} in plan.md for you.`)))];
}

// The check mark of a planning session.
async function startSession(session) {
  const { chat } = await ask("session", { repo: session.repo, n: session.n, next: session.next });
  await openPane({ chat });
}

function otherCard(c) {
  const repo = s.repos.find((r) => r.name === c.repo);
  return [holdPart(c), c.step ? h("p", {}, inline(c.step)) : null, c.detail ? h("div", { className: "body" }, markdown(c.detail)) : null,
    h("div", { className: "actions" },
      c.questions ? h("button", { type: "button", className: "btn main", onclick: act(async () => openPane({ card: c.id, chat: (await ask("questions", { card: c.id })).chat })) }, "Answer the questions") : null,
      repo.running || repo.only_look ? null : h("button", { type: "button", className: `btn ${c.questions ? "" : "main"}`, onclick: act(async () => { await ask("run", { repo: c.repo }); toast(`shipit starts in ${c.repo}.`); }) }, c.state === "approve plan" ? "Approve and build" : "Run shipit again"))];
}

async function done(c) {
  await ask("done", { card: c.id });
  await openPane(null);
  toast(c.state === "owner task" ? `Off your list. The app checks ${c.item} in plan.md with a small PR, and merges it.` : c.url ? "Off your list. The PR stays open on GitHub." : "Off your list. It comes back if the next run still needs you.");
}

// ---------------------------------------------------------------- an item that agents work on now

const clock = (at) => new Date(at * 1000).toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" });

function began(d) {
  const at = d.since || d.run, minutes = Math.max(0, Math.floor((Date.now() / 1000 - at) / 60));
  if (!d.works) return "No agent works on it now";
  return at ? `${d.since ? "This step" : "The run"} started at ${clock(at)}, ${minutes < 1 ? "less than one minute" : minutes === 1 ? "1 minute" : `${minutes} minutes`} ago` : "The start time is not known yet";
}

function drawWork() {
  // The elements stay, and only what is new changes. So the scroll position, the focus and a marked text stay.
  const { repo, item } = s.open.work;
  if (s.work?.of !== s.open.work) {
    const head = h("div", {}, h("h2", {}, "Opens…"), h("p", {}, repo)), card = h("div", { className: "card" }), time = h("span"), inner = h("div", {});
    const major = h("div", {}), actions = h("div", { className: "body" }), details = keeps(h("details", { className: "pr" }, h("summary", {}, "Details"), actions), localStorage, "work-details");
    inner.append(major, details);
    s.work = { of: s.open.work, head, card, time, major, actions, log: h("div", { className: "log", tabIndex: 0, role: "log", "aria-label": "What the agents do" }, inner), seen: new Set(), drawn: "", data: null };
    views.delete("pane");
    paneDrawn = "";
    $("pane").replaceChildren(h("header", { className: "head" }, head, h("button", { type: "button", className: "btn small", onclick: () => openPane(null) }, "Close")), card, cardBorder, s.work.log);
  }
  const w = s.work, d = w.data;
  if (!d) return;
  w.time.textContent = began(d);
  const { lines, steps, ...facts } = d, now = JSON.stringify(facts), end = nearEnd(w.log);
  if (now !== w.drawn) {
    const top = w.card.scrollTop, had = w.card.contains(document.activeElement);
    w.drawn = now;
    w.head.replaceChildren(h("h2", {}, d.name), h("p", {}, [d.word, repo, d.item || item].join(" · ")));
    w.card.replaceChildren(...[
      h("div", { className: "facts" }, h("span", {}, "Now: ", h("strong", {}, d.word)), d.provider ? h("span", {}, "Runs on: ", h("strong", {}, d.provider)) : null, w.time, d.url ? h("a", { href: d.url, target: "_blank", rel: "noreferrer" }, `PR ${d.url.split("/").at(-1)} on GitHub`) : h("span", {}, d.works ? "No PR yet" : "No PR known")),
      h("p", {}, h("strong", {}, "What it must do: "), d.task ? inline(d.task) : "not known yet"),
      d.done ? h("p", {}, h("strong", {}, "Done when: "), inline(d.done)) : null].filter(Boolean));
    if (had) w.card.querySelector("a")?.focus();
    w.card.scrollTop = top;
  }
  w.major.replaceChildren(...(steps.length
    ? steps.map((x) => h("p", { className: "msg" }, h("time", {}, x.at ? clock(x.at) : ""), ` ${x.text}`))
    : [h("p", { className: "empty" }, d.works ? "No major step yet." : "No major step is known, and no agent works on it now.")]));
  const fresh = lines.filter((x) => !w.seen.has(x.id));
  if (!w.seen.size) w.actions.replaceChildren(h("p", { className: "empty" }, lines.length ? "The newest actions of the agents. The last one is the newest." : "No action of an agent is known."));
  for (const x of fresh) {
    w.seen.add(x.id);
    w.actions.append(h("p", { className: `msg ${x.said ? "agent" : "tool"}` }, h("time", {}, clock(x.at)), ` ${x.text}`));
  }
  if (end) w.log.scrollTop = w.log.scrollHeight; // the owner reads an older line -> it does not move
}

async function loadWork() {
  const of = s.open?.work;
  if (!of) return;
  const data = await ask(`work?${new URLSearchParams(of)}`);
  if (s.open?.work !== of || s.work?.of !== of) return; // the owner opened another item in the meantime
  s.work.data = data;
  drawWork();
}

function followWork() {
  // The agents ended and the item waits for the owner: its card comes. It takes no focus, because the owner can write to the lead agent now.
  const { repo, item } = s.open.work, pr = item.startsWith("pr-") ? item.slice(3) : null;
  if (pr ? s.runs.some((r) => r.repo === repo && r.pr === pr) : s.repos.some((r) => r.name === repo && r.rows.some((x) => x.item === item && x.group === "works"))) return;
  const c = cards().find((x) => x.repo === repo && (pr ? x.url.endsWith(`/pull/${pr}`) : x.item === item));
  if (c) openPane({ card: c.id }, true);
}

setInterval(() => { if (!document.hidden) loadWork().catch(() => {}); }, 3000); // no answer: the last facts stay, and the list on the left says it

let paneDrawn = "";
function drawPane(force = true) {
  const o = s.open, app = $("app");
  app.classList.toggle("open", Boolean(o));
  $("pane").hidden = !o;
  setItemOpen(Boolean(o));
  drawTabs();
  if (force) drawLeadHead(); // it shows a second step too, and only one can be open
  if (!o) { views.delete("pane"); $("pane").replaceChildren(); paneDrawn = ""; return; }
  if (o.work) return drawWork();
  const c = o.card && card(o.card), chat = o.chat && s.chats.get(o.chat);
  const now = JSON.stringify([o, c, s.repos.find((r) => r.name === c?.repo)?.running]);
  if (!force && now === paneDrawn) return; // nothing changed: a half text and the focus stay
  const typing = $("pane").contains(document.activeElement) && document.activeElement.tagName === "TEXTAREA" ? document.activeElement : null;
  const label = typing?.getAttribute("aria-label"), at = typing?.selectionStart, bodyOpen = $("pane").querySelector("details.pr")?.open, old = views.get("pane"), scroll = old && !nearEnd(old.log) ? old.log.scrollTop : null;
  paneDrawn = now;
  const onBorder = document.activeElement === cardBorder;
  const title = c?.name || chat?.title || "This item does not wait for you any more";
  const picker = h("select", { "aria-label": "Agent of this chat", onchange: (e) => { s.provider = e.target.value; } }, Object.entries(s.accounts).filter(([, a]) => a.installed).map(([id, a]) => h("option", { value: id, selected: id === s.provider }, `${a.name} · ${nameOf(id, s.models[id]?.default)}`)));
  const parts = chatView("pane", o.chat || null, chat?.title?.startsWith("Questions") ? "Write to the planning agent" : "Talk about this", async () => (await ask("talk", { card: o.card, provider: s.provider })).chat);
  if (!o.chat && c) parts.at(-1).prepend(h("div", { className: "with" }, "Talk with", picker));
  paneHead.draw([h("h2", {}, title), h("p", {}, [c && (STATE[c.state] || c.state), c?.repo || chat?.repo, c?.item || chat?.item].filter(Boolean).join(" · "))],
    chat ? h("button", { type: "button", className: "btn small plain", title: "Take this chat off the list. Its messages stay on this Mac", onclick: act(async () => { await ask("remove", { chat: o.chat }); }) }, "End chat") : null,
    c ? twoSteps(`done ${c.id}`, "Done", "Yes, wipe its chat", () => done(c), { className: "btn small", title: c.pr && !c.pr.draft ? "Wipe its chat. A PR that is ready stays on your list" : "Take this off your list and wipe its chat" }) : null,
    h("button", { type: "button", className: "btn small", onclick: () => openPane(null) }, "Close"));
  // The top bar stays in the page, and all below it is new.
  if (paneHead.el.parentNode !== $("pane")) $("pane").replaceChildren(paneHead.el);
  while (paneHead.el.nextSibling) paneHead.el.nextSibling.remove();
  paneHead.controls(c || chat ? views.get("pane").bar : null);
  $("pane").append(...(c ? [h("div", { className: o.chat ? "card" : "card first" }, c.first ? orderPart(c) : null, (c.url ? prCard : c.state === "owner task" ? taskCard : otherCard)(c)), cardBorder] : []), ...(c || chat ? parts : []));
  const body = $("pane").querySelector("details.pr");
  if (body && bodyOpen !== undefined && old) body.open = bodyOpen;
  drawChat("pane");
  if (scroll !== null && old.chat === o.chat) views.get("pane").log.scrollTop = scroll;
  if (onBorder) cardBorder.focus();
  if (label) { const box = [...$("pane").querySelectorAll("textarea")].find((x) => x.getAttribute("aria-label") === label); box?.focus(); box?.setSelectionRange(at, at); }
}

async function openPane(what, quiet = false) { // quiet: the app opens it, not the owner
  if (what?.card && !what.chat) { // the newest chat of this item
    const at = card(what.card), work = at?.pr && !at.pr.fork ? `${at.repo}:${at.pr.branch}` : null; // the work chat that made this PR. A PR from a fork has no chat of its branch
    const mine = [...s.chats.values()].filter((c) => c.id === what.card || c.id.startsWith(`${what.card}:`) || c.id === work).sort((a, b) => b.at - a.at)[0];
    if (mine) what = { ...what, chat: mine.id };
  } else if (what?.chat && !what.card) {
    const c = cards().find((x) => what.chat === x.id || what.chat.startsWith(`${x.id}:`));
    if (c) what = { ...what, card: c.id };
  }
  try { await load(what?.chat); } catch (error) { return toast(error.message); }
  s.open = what;
  s.sure = null;
  s.changing = false;
  s.unread.delete(what?.chat);
  if (!quiet) s.view = what ? "pane" : "lead";
  s.work = null;
  $("app").dataset.view = s.view;
  drawPane();
  drawRail();
  if (what?.work) loadWork().catch((error) => toast(error.message));
  if (!quiet) (s.work?.log || views.get(what ? "pane" : "lead")?.box)?.focus({ preventScroll: true });
}

function drawTabs() {
  $("app").dataset.view = s.view;
  const tab = (id, text) => h("button", { type: "button", "aria-pressed": String(s.view === id), onclick: () => { s.view = id; drawTabs(); } }, text);
  $("tabs").replaceChildren(...[tab("rail", waitCount() ? `Work (${waitCount()})` : "Work"), tab("lead", "Lead agent"), s.open ? tab("pane", "Item") : null, terminalButton()].filter(Boolean));
}

// ---------------------------------------------------------------- the events of the server

function notify(text) {
  if (document.hidden && "Notification" in window && Notification.permission === "granted") new Notification("shipit home", { body: text });
}

const shown = () => waits().flatMap((g) => g.items).filter((i) => i.card); // the cards under "Waiting on you"
const ids = (items) => new Set(items.map((i) => i.card.id));
function news() {
  const now = shown();
  if (s.seen) for (const { card: c, chat, why } of now) if (!s.seen.has(c.id) && !(chat && asks(chat))) { s.seen.add(c.id); notify(`${c.name}: ${why || STATE[c.state] || c.state}`); } // a chat that asks gave its own notification
  s.seen = ids(now);
}

const redraw = (chat) => { for (const [where, v] of views) if (v.chat === chat) drawChat(where); };
const later = new Set();
function soon(chat) { // many small texts come in each second: draw at most one time for each picture of the screen
  if (!later.size) requestAnimationFrame(() => { const all = [...later]; later.clear(); all.forEach(redraw); });
  later.add(chat);
}

function take(m) {
  if (m.type === "state") {
    s.repos = m.repos;
    s.runs = m.runs;
    news();
    drawRail();
    if (s.open?.work) followWork();
    if (s.open) drawPane(false);
    drawTabs();
  } else if (m.type === "version") takeVersion(m.version);
  else if (m.type === "accounts") {
    s.accounts = m.accounts;
    drawRail();
  } else if (m.type === "provider") {
    s.chosen = m.provider;
    s.provider = m.provider.now;
    drawRail();
    if (s.open && !s.open.chat) drawPane(); // its choice of an agent starts with the new provider
  } else if (m.type === "models") {
    s.models = m.models;
    if (s.open && !s.open.chat) drawPane(); // its choice of an agent names the model
    [...views.keys()].forEach(drawChat);
  } else if (m.type === "usage") takeUsage(m.usage);
  else if (m.type === "entry") {
    if (m.entry.role === "agent") {
      s.live.delete(m.chat);
      if (m.chat !== LEAD && s.open?.chat !== m.chat) { s.unread.add(m.chat); drawRail(); }
    }
    (s.entries.get(m.chat) || s.coming.get(m.chat))?.push(m.entry);
    soon(m.chat);
  } else if (m.type === "delta") {
    s.live.set(m.chat, (s.live.get(m.chat) || "") + m.text);
    soon(m.chat);
  } else if (m.type === "chat") {
    const before = s.chats.get(m.chat);
    s.chats.set(m.chat, m.about);
    if (!m.about.busy) s.live.delete(m.chat);
    if (m.about.asks.length > (before?.asks.length || 0) || (m.about.question && !before?.question)) notify(`${m.about.title}: a question for you`);
    news();
    drawRail();
    drawTabs();
    soon(m.chat);
  } else if (m.type === "gone") {
    s.chats.delete(m.chat);
    s.entries.delete(m.chat);
    if (s.open?.chat === m.chat) openPane(s.open.card ? { card: s.open.card } : null);
    news();
    drawRail();
    drawTabs();
  } else if (m.type === "terminals") shells.set(m.terminals);
  else if (m.type === "said") toast(m.text);
  else if (m.type === "clear") {
    s.chats.set(m.chat, m.about);
    s.entries.set(m.chat, []);
    s.live.delete(m.chat);
    drawRail();
    soon(m.chat);
  } else if (m.type === "open") openPane({ card: m.card });
}

async function start() {
  const all = await ask("start");
  Object.assign(s, { repos: all.repos, runs: all.runs, accounts: all.accounts, models: all.models, chosen: all.provider, provider: s.provider || all.provider.now, root: all.root, limits: all.limits, chats: new Map(all.chats.map((c) => [c.id, c])), connected: true });
  takeUsage(all.usage);
  shells.set(all.terminals);
  s.entries.clear();
  s.coming.clear();
  s.live.clear();
  await load(LEAD);
  if (s.open?.chat) await load(s.open.chat).catch(() => {});
  s.seen = ids(shown());
  if (!views.has("lead")) drawLead(); else drawChat("lead");
  drawPane();
  takeVersion(all.version); // last: it draws the list on the left too
}

async function door() {
  // This browser is not logged in, or the app does not run.
  const status = await fetch("/api/start").then((r) => r.status, () => 503);
  if (views.has("lead") || $("lead").dataset.door === String(status)) return;
  $("lead").dataset.door = status;
  $("lead").replaceChildren(h("div", { className: "log" }, h("div", { className: "hello" }, ...(status === 403
    ? [h("h1", {}, "Is this your browser?"), h("p", {}, "This browser opens shipit home for the first time. Press the button, then press Allow in the dialog of your Mac. You do this one time."),
      h("button", { type: "button", className: "btn main", onclick: act(async () => { await ask("knock", {}); location.reload(); }) }, "Let this browser in")]
    : [h("h1", {}, "shipit home starts…"), h("p", {}, "This page opens by itself when it is ready. Not after one minute? Run this in a terminal:"), codeBlock("irs home")]))));
}

function connect() {
  const events = new EventSource("/events");
  events.onopen = () => start().catch((e) => toast(e.message)); // also after a break: get all of it again
  events.onmessage = (e) => take(JSON.parse(e.data));
  events.onerror = () => {
    s.connected = false;
    if (views.has("lead")) drawRail();
    else door();
    if (events.readyState === EventSource.CLOSED) setTimeout(connect, 5000); // an answer with an error: the browser does not try again by itself
  };
}
shells.setUp({ ask, toast, changed: drawRail });
for (const [key, text] of JSON.parse(sessionStorage.getItem("drafts") || "[]")) s.drafts.set(key, text); // from before a reload for a new version
sessionStorage.removeItem("drafts");
connect();

document.addEventListener("keydown", (e) => {
  if (e.target.closest?.(".xterm")) return; // each key belongs to the program in the terminal
  if (e.key === "Escape" && s.open) openPane(null);
  if (e.key === "/" && !/^(TEXTAREA|INPUT|SELECT)$/.test(document.activeElement.tagName)) { e.preventDefault(); s.view = "lead"; drawTabs(); views.get("lead")?.box.focus(); }
});
$("app").dataset.view = "lead";
