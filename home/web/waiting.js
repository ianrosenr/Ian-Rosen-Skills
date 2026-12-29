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

function place(card, cards, chats, runs) {
  // {part, chat} of one card. part null: a run corrects the PR, and "Working" has a row for that run already.
  const mine = chats.filter((x) => cardOf(x, cards) === card), asker = mine.find(asks);
  if (asker) return { part: "Questions", chat: asker };
  const busy = isPr(card) && mine.find((x) => x.busy);
  if (busy || (isPr(card) && card.held && !hasQuestion(card))) return { part: "Working", chat: busy };
  if (isPr(card) && runs.some((r) => r.repo === card.repo && String(r.pr) === String(card.pr?.number))) return { part: null };
  return { part: hasQuestion(card) ? "Questions" : isPr(card) ? "PRs" : "Tasks" };
}

export function waiting(cards, chats, runs) {
  // [{title, items: [{card, chat}]}], with no empty one. chat: the one that asks. A card takes one chat. Each other chat that asks has its own row.
  const all = cards.map((card) => ({ card, ...place(card, cards, chats, runs) }));
  const alone = chats.filter((x) => asks(x) && !all.some((i) => i.chat === x)).map((chat) => ({ part: "Questions", chat }));
  return ["PRs", "Questions", "Tasks"].map((title) => ({ title, items: [...all, ...alone].filter((i) => i.part === title).map(({ card, chat }) => ({ card, chat })) })).filter((g) => g.items.length);
}

export function working(cards, chats) {
  // {rows: [{card, chat}], others: [chat]}. rows: the PRs that a chat works on, and the PRs on hold with no question. others: the chats that work and are not in such a row.
  const rows = cards.map((card) => ({ card, ...place(card, cards, chats, []) })).filter((i) => i.part === "Working").map(({ card, chat }) => ({ card, chat }));
  return { rows, others: chats.filter((x) => x.busy && !asks(x) && !rows.some((i) => i.chat === x)) };
}
