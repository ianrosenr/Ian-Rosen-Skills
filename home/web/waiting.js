// What waits for the owner, in its subsections. No element of the page is here, so tests/test_home.py can run it.
// home/waiting.py is the Python version of these rules. A test compares them.

export const asks = (chat) => chat.asks.length > 0 || chat.question;

const isPr = (c) => /^(PR(?! closed)|plan PR|docs PR)/.test(c.state);
const hasQuestion = (c) => Boolean(c.questions) || c.state === "andon" || c.conflict?.kind === "question";

// A work chat has its branch name in its id, and no item.
const belongs = (chat, c) => chat.repo === c.repo && (Boolean(chat.item) && chat.item === c.item || Boolean(c.pr) && chat.id === `${c.repo}:${c.pr.branch}`);

function place(card, chats, runs) {
  // {part, chat} of one card. part null: a run corrects the PR, and "Working" has a row for that run already.
  const mine = chats.filter((x) => belongs(x, card)), asker = mine.find(asks);
  if (asker) return { part: "Questions", chat: asker };
  const busy = isPr(card) && mine.find((x) => x.busy);
  if (busy) return { part: "Working", chat: busy };
  if (isPr(card) && runs.some((r) => r.repo === card.repo && String(r.pr) === String(card.pr?.number))) return { part: null };
  return { part: hasQuestion(card) ? "Questions" : isPr(card) ? "PRs" : "Tasks" };
}

export function waiting(cards, chats, runs) {
  // [{title, items: [{card, chat}]}], with no empty one. chat: the one that asks. An item with a card shows one time, so its chat goes with the card.
  const all = cards.map((card) => ({ card, ...place(card, chats, runs) }));
  const alone = chats.filter((x) => asks(x) && !cards.some((c) => belongs(x, c))).map((chat) => ({ part: "Questions", chat }));
  return ["PRs", "Questions", "Tasks"].map((title) => ({ title, items: [...all, ...alone].filter((i) => i.part === title).map(({ card, chat }) => ({ card, chat })) })).filter((g) => g.items.length);
}

export function working(cards, chats) {
  // {rows: [{card, chat}], others: [chat]}. rows: the PRs that a chat works on. others: the chats that work and have no such row.
  const rows = cards.map((card) => ({ card, ...place(card, chats, []) })).filter((i) => i.part === "Working").map(({ card, chat }) => ({ card, chat }));
  return { rows, others: chats.filter((x) => x.busy && !asks(x) && !rows.some((i) => belongs(x, i.card))) };
}
