// What waits for the owner, in its subsections. No element of the page is here, so tests/test_home.py can run it.
// home/waiting.py is the Python version of these rules. A test compares them.

export const asks = (chat) => chat.asks.length > 0 || chat.question;

const isPr = (c) => /^(PR(?! closed)|plan PR|docs PR)/.test(c.state);
const hasQuestion = (c) => Boolean(c.questions) || c.state === "andon" || c.conflict?.kind === "question";

// One card for each chat: the card of its id, else the PR of its branch (a work chat has no item), else the first card of its item.
// A PR from a fork gets a chat only by the card id.
function cardOf(chat, cards) {
  return cards.find((c) => chat.id === c.id || chat.id.startsWith(`${c.id}:`))
    || cards.find((c) => c.pr && !c.pr.fork && chat.repo === c.repo && chat.id === `${c.repo}:${c.pr.branch}`)
    || cards.find((c) => !c.pr?.fork && chat.item && chat.repo === c.repo && chat.item === c.item);
}

// All that the row and the card say about the open questions of an item: no question text, command or path.
export function questionLine(card) {
  const n = card.questions.count;
  return n ? `${n} open question${n === 1 ? "" : "s"} wait${n === 1 ? "s" : ""} for you` : "Open questions wait for you";
}

// The chats that show only in the row of "Question sessions". sessions: the next one of each repo (home/question_sessions.py).
export const inSession = (cards, sessions) => new Set([...sessions.map((x) => x.chat), ...cards.filter((c) => c.questions).map((c) => `${c.id}:questions`)]);

function place(card, cards, chats, runs) {
  // {part, chat} of one card. part null: a run corrects the PR, and "Working" has a row for that run already.
  const mine = chats.filter((x) => cardOf(x, cards) === card), asker = mine.find(asks);
  if (card.questions) return { part: "Question sessions", chat: asker };
  if (asker) return { part: "Questions", chat: asker };
  const busy = isPr(card) && mine.find((x) => x.busy);
  if (busy) return { part: "Working", chat: busy };
  if (isPr(card) && runs.some((r) => r.repo === card.repo && String(r.pr) === String(card.pr?.number))) return { part: null };
  return { part: hasQuestion(card) ? "Questions" : isPr(card) ? "PRs" : "Tasks" };
}

export function waiting(cards, chats, runs, sessions = []) {
  // [{title, items: [{card, chat} or {session, chat}]}], with no empty one. chat: the one that asks. A card takes one chat. Each other chat that asks has its own row.
  const all = cards.map((card) => ({ card, ...place(card, cards, chats, runs) }));
  const hidden = inSession(cards, sessions);
  const alone = chats.filter((x) => asks(x) && !hidden.has(x.id) && !all.some((i) => i.chat === x)).map((chat) => ({ part: "Questions", chat }));
  const next = sessions.map((session) => ({ part: "Question sessions", session, chat: chats.find((x) => x.id === session.chat) }));
  return ["PRs", "Questions", "Tasks", "Question sessions"].map((title) => ({ title, items: [...all, ...alone, ...next].filter((i) => i.part === title).map(({ card, session, chat }) => (session ? { session, chat } : { card, chat })) })).filter((g) => g.items.length);
}

export function working(cards, chats, sessions = []) {
  // {rows: [{card, chat}], others: [chat]}. rows: the PRs that a chat works on. others: the chats that work and are not in such a row.
  const rows = cards.map((card) => ({ card, ...place(card, cards, chats, []) })).filter((i) => i.part === "Working").map(({ card, chat }) => ({ card, chat }));
  const hidden = inSession(cards, sessions);
  return { rows, others: chats.filter((x) => x.busy && !asks(x) && !hidden.has(x.id) && !rows.some((i) => i.chat === x)) };
}
