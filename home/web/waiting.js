// What waits for the owner, in its subsections. No element of the page is here, so tests/test_home.py can run it.
// home/waiting.py is the Python version of these rules. A test compares them.

export const asks = (chat) => chat.asks.length > 0 || chat.question;

const isPr = (c) => /^(PR(?! closed)|plan PR|docs PR)/.test(c.state);
const hasQuestion = (c) => Boolean(c.questions) || c.state === "andon" || c.conflict?.kind === "question" || c.checkfix?.kind === "failed";

// One card for each chat: the card of its id, else the PR of its branch (a work chat has no item), else the first card of its item.
// A PR from a fork gets a chat only by the card id.
function cardOf(chat, cards) {
  return cards.find((c) => chat.id === c.id || chat.id.startsWith(`${c.id}:`))
    || cards.find((c) => c.pr && !c.pr.fork && chat.repo === c.repo && chat.id === `${c.repo}:${c.pr.branch}`)
    || cards.find((c) => !c.pr?.fork && chat.item && chat.repo === c.repo && chat.item === c.item);
}

// The subsection of each next session. sessions: the next one of each repo (home/question_sessions.py).
const PART = { grill: "Grill", architecture: "Architecture", ready: "Ready checks" };
// The chats that show only in the row of their session.
export const inSession = (sessions) => new Set(sessions.map((x) => x.chat));

function places(card, cards, chats, runs) {
  // Each {part, chat} of one card. A PR that is not a draft is always in "PRs": only the draft flag of GitHub or a hold takes it out.
  // A draft is in "Questions" or "Working", and else in "Drafts". A run or a row of its repo (card.works) shows it under "Working" already.
  const mine = chats.filter((x) => cardOf(x, cards) === card), asker = mine.find(asks);
  if (!isPr(card)) return [asker ? { part: "Questions", chat: asker } : { part: hasQuestion(card) ? "Questions" : "Tasks" }];
  const busy = mine.find((x) => x.busy), draft = Boolean(card.pr?.draft), held = Boolean(card.held);
  const out = draft || held ? [] : [{ part: "PRs", chat: asker || busy }];
  if (asker || hasQuestion(card)) out.push({ part: "Questions", chat: asker });
  if (!asker && busy) out.push({ part: "Working", chat: busy });
  const run = runs.some((r) => r.repo === card.repo && String(r.pr) === String(card.pr?.number));
  if (held && !out.length && !card.works) out.push({ part: "Working" }); // it does not wait for the owner
  if (!out.length && !card.works && !run) out.push({ part: "Drafts" });
  return out;
}

const all = (cards, chats, runs) => cards.flatMap((card) => places(card, cards, chats, runs).map((p) => ({ card, ...p })));

export function waiting(cards, chats, runs, sessions = []) {
  // [{title, items: [{card, chat} or {session, chat}]}], with no empty one. chat: the one that asks. A card takes one chat. Each other chat that asks has its own row.
  const found = all(cards, chats, runs);
  const hidden = inSession(sessions);
  const alone = chats.filter((x) => asks(x) && !hidden.has(x.id) && !found.some((i) => i.chat === x)).map((chat) => ({ part: "Questions", chat }));
  const next = sessions.map((session) => ({ part: PART[session.next], session, chat: chats.find((x) => x.id === session.chat) }));
  return ["PRs", "Questions", "Tasks", ...Object.values(PART)].map((title) => ({ title, items: [...found, ...alone, ...next].filter((i) => i.part === title).map(({ card, session, chat }) => (session ? { session, chat } : { card, chat })) })).filter((g) => g.items.length);
}

export function drafts(cards, chats, runs) {
  // [{card}]: the draft PRs that no other part shows. They do not wait for the owner.
  return all(cards, chats, runs).filter((i) => i.part === "Drafts").map(({ card }) => ({ card }));
}

export function working(cards, chats, sessions = []) {
  // {rows: [{card, chat}], others: [chat]}. rows: the PRs that a chat works on, and the PRs on hold with no question. others: the chats that work and are not in such a row.
  const rows = all(cards, chats, []).filter((i) => i.part === "Working").map(({ card, chat }) => ({ card, chat }));
  const hidden = inSession(sessions);
  return { rows, others: chats.filter((x) => x.busy && !asks(x) && !hidden.has(x.id) && !rows.some((i) => i.chat === x)) };
}
