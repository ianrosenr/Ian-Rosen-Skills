## Accuracy
- Describe what exists in the code at the end of this change. Read the code. Do not trust the plan alone.
- You cannot confirm a hop detail in the code or in the source that `docs/outside-systems.md` names -> write "not checked" in its hop line. Never guess.
- Parts that are planned and not built: show them grey (`style.opacity: 0.35` in the diagram), with the label "coming in chunk N". Never describe them as working.
- Update, do not rewrite: keep the text of earlier chunks that is still true, correct what changed, and add a "What changed" entry.
- You correct or add a fact -> `grep` the page for each other statement about it (same paragraph, lists, parts, glossary), and correct each one.
- A claim about what a test proves names the test and matches its asserts. A result from a manual check (for example in an ADR) is called a manual check, never a test.
