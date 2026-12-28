// What waits for the owner, in its subsections. No element of the page is here, so tests/test_home.py can run it.

export const asks = (chat) => chat.asks.length > 0 || chat.question;

const isPr = (c) => /^(PR(?! closed)|plan PR|docs PR)/.test(c.state);
const hasQuestion = (c) => Boolean(c.questions) || c.state === "andon" || c.conflict?.kind === "question";

export function waiting(cards, chats) {
  // [{title, items: [{card, chat}]}], with no empty one. chat: the one that asks. A chat goes with one card: the card of its id, else a card of its item.
  // A card takes one chat. Each other chat that asks has its own row.
  const chatOf = new Map();
  for (const chat of chats.filter(asks)) {
    const card = cards.find((c) => chat.id === c.id || chat.id.startsWith(`${c.id}:`)) || cards.find((c) => chat.item && chat.repo === c.repo && chat.item === c.item);
    const key = card && !chatOf.has(card) ? card : chat;
    chatOf.set(key, chat);
  }
  const all = cards.map((card) => ({ card, chat: chatOf.get(card) }));
  const alone = [...chatOf].filter(([key, chat]) => key === chat).map(([, chat]) => ({ chat }));
  const kind = (i) => i.chat || hasQuestion(i.card) ? "Questions" : isPr(i.card) ? "PRs" : "Tasks";
  return ["PRs", "Questions", "Tasks"].map((title) => ({ title, items: [...all, ...alone].filter((i) => kind(i) === title) })).filter((g) => g.items.length);
}
