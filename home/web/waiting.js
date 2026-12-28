// What waits for the owner, in its subsections. No element of the page is here, so tests/test_home.py can run it.

export const asks = (chat) => chat.asks.length > 0 || chat.question;

const isPr = (c) => /^(PR(?! closed)|plan PR|docs PR)/.test(c.state);
const hasQuestion = (c) => Boolean(c.questions) || c.state === "andon";

export function waiting(cards, chats) {
  // [{title, items: [{card, chat}]}], with no empty one. chat: the one that asks. An item with a card shows one time, so its chat goes with the card.
  const asking = chats.filter(asks), of = (c) => asking.find((x) => x.item && x.repo === c.repo && x.item === c.item);
  const all = cards.map((card) => ({ card, chat: of(card) }));
  const alone = asking.filter((x) => !all.some((i) => i.chat && x.repo === i.card.repo && x.item === i.card.item)).map((chat) => ({ chat }));
  const kind = (i) => i.chat || hasQuestion(i.card) ? "Questions" : isPr(i.card) ? "PRs" : "Tasks";
  return ["PRs", "Questions", "Tasks"].map((title) => ({ title, items: [...all, ...alone].filter((i) => kind(i) === title) })).filter((g) => g.items.length);
}
