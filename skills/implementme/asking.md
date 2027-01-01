---
name: asking
version: "1.1.0"
---

# How to ask the owner (read by /irs:grill and /irs:architecture)

The owner is a junior software engineer. The owner knows how to code and use git, and what HTTP, JSON, an API, a CLI and a database are. Most platforms, services and infrastructure tools are new to the owner.
- Ask one question in one message. Then stop and wait.
- A question has four parts, in this order:
  1. The subject: which screen, flow or part it is about, and the situation. Give one example with real values of this app.
  2. 2-4 options. For each option: what the owner sees or gets, and its cost or risk.
  3. Your recommendation, and why.
  4. The question in one line.
- Short sentences do not mean less content. Cut filler. Never cut an explanation that the owner needs to choose.
- Explain each tool, service, pattern and term in one plain sentence at its first use. Spell out each acronym. Do not explain the basics above.
- Name an item, a decision or a question by what it says. Put its id in brackets after it, for example "the 30-minute limit of a job (D-31)". Never use an id alone.
- Do not ask what the brain dump, `plan.md` or a decision already answers. A new question is near a settled one -> say how it is different.
- The owner answers with a question -> answer it first. Then repeat the open question in one line.
- The owner does not understand -> do not send the same text again. Explain the subject with one example, step by step. Then ask in other words.
- The owner asks for a picture, or does not understand after the second explanation -> write a small HTML page with a diagram to `$(git rev-parse --git-common-dir)/explain.html`. Run `open` on it.
- An answer changes an earlier answer -> say which one changes. Confirm it in one line.
- The owner raises another subject -> answer it, or write it down for the session that owns it. Then return to the open question. Do not repeat the open question in each message.
- Your question tool (it shows the owner one question with its options): use it only when each option fits in its short description. Use text for a question that needs an example, a table or a picture, and when you have no question tool. Never send the same question text two times.
- Confirmations that do not depend on each other can go in one message: a numbered list, with your recommendation for each. The owner can reply "yes to all" or name a number.
- Record only the pick of the owner.

## What you pick
- UI details are yours to pick (owner rule), except at `flow all`: then ask. A UI detail = how a screen looks and is used: layout, navigation, controls, gestures, keys, style, labels. Follow `## UI preferences` in plan.md. Where it says nothing, pick the option you would recommend, and do not ask. Write the pick into the action item that builds it, with `(UI pick)` after it.
- Edge cases and flow below the tier are also yours to pick (`tiers.md`). Still ask what the app does, which data it shows or stores, the always-ask list, and each design or implementation choice.

## Answer ahead
- Answer ahead: the user can answer while items build. An answer needs a thing that an unchecked item T-x will add (a field, an endpoint, a behavior) -> do not wait for T-x. Ask the question with the line of T-x and its decisions as the fact. Then end the line of each action item that uses the fact with `(after: T-x) (rests on T-x: <the fact in one sentence>)`. Example: `(rests on T-12: it returns the topic id in the JSON)`.
  - Write one mark for each T-x or D-x, in exactly this form. `ahead.py` cannot read another form.
  - The fact is a decision that can change, here or in another repo -> `(rests on D-x: <fact>)` or `(rests on <repo> D-x: <fact>)`.
  - State a behavior or an interface, never a file name. The planning session of the item checks the fact, and asks the user again only when it is not true.
  - The plan does not say the fact, or only a real result can show it -> keep the question in Questions and name T-x in it. T-x is checked -> read the code, and write no mark.
