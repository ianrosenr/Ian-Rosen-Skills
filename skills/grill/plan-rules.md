---
name: plan-rules
version: "1.0.0"
---

# Rules for the chunks and action items of plan.md (read by /irs:grill, /irs:architecture, /irs:ready, /irs:implementme)

- Chunk = one capability the user can see or check when it is done (a component, an integration, one decision, or the first release). One grill and one architecture session settle it. 2-10 action items build it (owner tasks not counted), so the user can review its plan commit (plan.md and ADRs) in about one hour. One item -> merge into a related chunk next to it, except a decision chunk, a new-repo chunk or the first release. Two unrelated capabilities or more than 10 items -> split.
- Walking skeleton = production-quality code with bare-bones scope: the smallest end-to-end version that shows how the app looks and feels. Not throwaway: tests, error handling and security are real. Cut scope, never quality.
- Action item = one PR that delivers one feature end to end, e.g. a field stored and returned by the API. Aim for 200 or fewer changed lines (tests counted; fixtures, lock files and generated files not): reviews find the most defects there. Split an item only above about 400 changed lines, or for two parts of the code that do not depend on each other. Never split one feature into a store item and a return item.
- Item order and waves: `(after: T-a, T-b)` at the end of an item line names the items it needs; `(after: none)` = it needs none. No mark = after the item above it in plan.md. /irs:shipit builds at the same time each item whose `after:` items are checked on main (a wave), one PR each. A blank line separates two item lines, so parallel PRs that check off items do not conflict. An item built in another repo ends with `(repo: <name>)`; an owner task has `(owner task)` in its name. `(rests on T-a: <fact>)` after the `after:` mark = the user gave an answer before T-a was built; the planning session of the item checks the fact (D-a: a decision that can change).
- Architecture page: each chunk has the line `Architecture page: rework` or `Architecture page: skip: <why>`, set by its /irs:architecture session. Rework only for a larger change: a component added or removed (service, database, queue, outside service), a hop between components added or changed, or a new trust boundary. Each PR that makes such a change also updates an existing page in the same PR. Rework -> the chunk's last item checks and completes all of `docs/architecture/` (page and diagram, no video). Skip -> no page item.
- Chunk status: draft -> ready (user, via /irs:ready) -> done (the next /irs:ready, once every item is checked).
- Done chunk: the next /irs:ready shortens it to its header, its description and one line per action item (`- [x] T-n: <short name>`). The description says what exists now. The full item text is in git history.
- A chunk built in another repo ends its header with `| repo: <name>`.
