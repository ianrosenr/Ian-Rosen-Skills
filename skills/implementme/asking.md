---
name: asking
version: "1.0.1"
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
