// What waits for the owner, in its subsections. No element of the page is here, so tests/test_home.py can run it.
// home/waiting.py is the Python version of these rules. A test compares them.

export const asks = (chat) => chat.asks.length > 0 || chat.question;

const isPr = (c) => /^(PR(?! closed)|plan PR|docs PR)/.test(c.state);
const hasQuestion = (c) => Boolean(c.questions) || c.state === "andon" || c.conflict?.kind === "question" || c.checkfix?.kind === "failed";

// One card for each chat: the card of its id, else its PR, else the PR of its branch (a work chat has no item), else the first card of its item.
// chat.pr: the PR that a work chat works on or asks about, also of another branch. 0: none.
// A PR from a fork gets a chat only by the card id.
function cardOf(chat, cards) {
  return cards.find((c) => chat.id === c.id || chat.id.startsWith(`${c.id}:`))
    || cards.find((c) => c.pr && !c.pr.fork && chat.repo === (c.pr.repo || c.repo) && chat.pr === c.pr.number)
    || cards.find((c) => c.pr && !c.pr.fork && chat.repo === (c.pr.repo || c.repo) && chat.id === `${chat.repo}:${c.pr.branch}`)
    || cards.find((c) => !c.pr?.fork && chat.item && chat.repo === c.repo && chat.item === c.item);
}

// The subsection of each next session. sessions: the next one of each repo (home/question_sessions.py).
const PART = { grill: "Grill", architecture: "Architecture", ready: "Ready checks" };
// The chats that show only in the row of their session.
export const inSession = (sessions) => new Set(sessions.map((x) => x.chat));

// The words for a conflict that no agent corrects now. "": no conflict.
const conflictWhy = (card) => (["failed", "off"].includes(card.conflict?.kind) || card.pr?.conflict ? "the app does not correct its conflict with main" : "");

function notReady(card) {
  // {part, why} of a PR that no agent works on, and that the owner cannot merge now. null: the owner can merge it. card.works says that the app corrects it.
  const kind = card.conflict?.kind, fix = card.checkfix?.kind, pr = card.pr, failed = pr?.checks === "failed";
  if (kind === "later") return { part: "Working", why: "the app corrects its conflict after a usage limit" };
  if (card.away) return { part: "Tasks", why: "its repo is not in the window" };
  if (fix === "later") return { part: "Working", why: "the app corrects its failed check after a usage limit" };
  if (fix === "wait") return { part: "Working", why: "GitHub does not say yet why its check failed" };
  const why = [conflictWhy(card), failed ? "a check failed" : ""].filter(Boolean).join(" · ");
  if (why) return { part: "Tasks", why };
  if (pr?.checks === "running") return { part: "Working", why: "checks run" };
  return pr && pr.conflict !== null ? null : { part: "Working", why: "conflict not known yet" };
}

function place(card, cards, chats, runs) {
  // The one {part, chat, why} of a card. "Row": a row of its repo or of its run shows it under "Working".
  const mine = chats.filter((x) => cardOf(x, cards) === card), asker = mine.find(asks);
  if (asker || hasQuestion(card)) return { part: "Questions", chat: asker };
  if (!isPr(card) && !card.pr) return { part: "Tasks" };
  const busy = mine.find((x) => x.busy);
  if (busy) return { part: "Working", chat: busy };
  if (card.works) return { part: "Row" };
  if (card.held) return { part: "Working" }; // it does not wait for the owner
  if (runs.some((r) => r.repo === (card.pr?.repo || card.repo) && String(r.pr) === String(card.pr?.number))) return { part: "Row" };
  if (!isPr(card)) return { part: "Tasks" };
  const comes = card.conflict?.kind === "later" || ["later", "wait"].includes(card.checkfix?.kind);
  if (card.pr?.draft && !comes) { // a draft that the app will correct is under "Working", with that reason
    const stuck = card.pr.stuck; // undefined: not a draft of shipit, or the owner set it back
    const why = stuck === undefined ? "" : [conflictWhy(card), stuck].filter(Boolean).join(" · ");
    return why ? { part: "Tasks", why } : { part: "Drafts" };
  }
  return notReady(card) || { part: "PRs" };
}

export const places = (cards, chats, runs) => cards.map((card) => ({ card, ...place(card, cards, chats, runs) }));

export function repoRows(cards, chats, runs) {
  // Which rows of a repo and of a run show under "Working". A PR that has its own row gets no second one.
  const prs = places(cards, chats, runs).filter((i) => isPr(i.card) || i.card.pr);
  return {
    item: (repo, item) => {
      const same = prs.filter((i) => (i.card.repo === repo && i.card.item === item) || ((i.card.pr?.repo || i.card.repo) === repo && `pr-${i.card.pr?.number}` === item));
      return !same.length || same.some((i) => i.part === "Row");
    },
    run: (run) => !prs.some((i) => (i.card.pr?.repo || i.card.repo) === run.repo && String(i.card.pr?.number) === String(run.pr) && (i.part !== "Row" || i.card.works)),
  };
}

export function waiting(cards, chats, runs, sessions = []) {
  // [{title, items: [{card, chat} or {session, chat}]}], with no empty one. chat: the one that asks. A card takes one chat. Each other chat that asks has its own row.
  const found = places(cards, chats, runs);
  const hidden = inSession(sessions);
  const alone = chats.filter((x) => asks(x) && !hidden.has(x.id) && !found.some((i) => i.chat === x)).map((chat) => ({ part: "Questions", chat }));
  const next = sessions.map((session) => ({ part: PART[session.next], session, chat: chats.find((x) => x.id === session.chat) }));
  return ["PRs", "Questions", "Tasks", ...Object.values(PART)].map((title) => ({ title, items: [...found, ...alone, ...next].filter((i) => i.part === title).map(({ card, session, chat, why }) => (session ? { session, chat } : { card, chat, why })) })).filter((g) => g.items.length);
}

export function drafts(cards, chats, runs) {
  // [{card}]: the draft PRs that no other part shows. They do not wait for the owner.
  return places(cards, chats, runs).filter((i) => i.part === "Drafts").map(({ card }) => ({ card }));
}

export function working(cards, chats, runs, sessions = []) {
  // {rows: [{card, chat, why}], others: [chat]}. rows: the PRs under "Working" that no row of a repo or run shows. others: the chats that work and are not in such a row.
  const rows = places(cards, chats, runs).filter((i) => i.part === "Working").map(({ card, chat, why }) => ({ card, chat, why }));
  const hidden = inSession(sessions);
  return { rows, others: chats.filter((x) => x.busy && !asks(x) && !hidden.has(x.id) && !rows.some((i) => i.chat === x)) };
}
