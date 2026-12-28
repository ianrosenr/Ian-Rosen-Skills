---
name: plan-rules
version: "1.1.0"
---

# Rules for the chunks and action items of plan.md (read by /irs:grill, /irs:architecture, /irs:ready, /irs:implementme)

- Chunk = one capability the user can see or check when it is done (a component, an integration or one decision). One grill and one architecture session settle it. 2-10 action items build it (owner tasks not counted), so the user can review its plan commit (plan.md and ADRs) in about one hour. One item -> merge into a related chunk of the same version next to it, except a decision chunk or a new-repo chunk. Two unrelated capabilities or more than 10 items -> split.
- Walking skeleton = production-quality code with bare-bones scope: the smallest end-to-end version that shows how the app looks and feels. Not throwaway: tests, error handling and security are real. Cut scope, never quality.
- Action item = one PR that delivers one feature end to end, e.g. a field stored and returned by the API. Aim for 200 or fewer changed lines (tests counted; fixtures, lock files and generated files not): reviews find the most defects there. Split an item only above about 400 changed lines, or for two parts of the code that do not depend on each other. Never split one feature into a store item and a return item.
- Item order and waves: `(after: T-a, T-b)` at the end of an item line names the items it needs; `(after: none)` = it needs none. No mark = after the item above it in plan.md. /irs:shipit builds at the same time each item whose `after:` items are checked on main (a wave), one PR each. A blank line separates two item lines, so parallel PRs that check off items do not conflict. An item built in another repo ends with `(repo: <name>)`; an owner task has `(owner task)` in its name. `(rests on T-a: <fact>)` after the `after:` mark = the user gave an answer before T-a was built; the planning session of the item checks the fact (D-a: a decision that can change).
- Architecture page: each chunk has the line `Architecture page: rework` or `Architecture page: skip: <why>`, set by its /irs:architecture session. Rework only for a larger change: a component added or removed (service, database, queue, outside service), a hop between components added or changed, or a new trust boundary. Each PR that makes such a change also updates an existing page in the same PR. Rework -> the chunk's last item checks and completes all of `docs/architecture/` (page and diagram, no video). Skip -> no page item.
- Chunk status: draft -> ready (user, via /irs:ready) -> done (the next /irs:ready, once every item is checked).
- Done chunk: the next /irs:ready shortens it to its header, its description and one line per action item (`- [x] T-n: <short name>`). The description says what exists now. The full item text is in git history.
- A chunk built in another repo ends its header with `| repo: <name>`, after the version.

## Versions
A plan is a list of versions, in build order. The user can use each version from start to end on its real infrastructure.
Form: `## Chunks` starts with one line for each version: `- Version N: <what the user can do after it>`. Each chunk header names its version after the status: `### Chunk 7: <name> | status: draft | version: 2`. A version can have more than one chunk. The chunks are in the order of their versions, so chunk 7 can come before chunk 3.

1. Version 1 is the infrastructure that the app needs to run (server, deploy, network, login), with the smallest app on it. Infrastructure comes before code, because code can change later. Never plan temporary infrastructure to look at the code.
2. The next versions deliver the core purpose in Vision, most important first.
3. **Late work** comes after the core versions: work that protects data, sends alerts or handles rare failures. Examples: backup, restore tests, monitoring. An owner task for such work moves with it (for example, make a backup password and test it).
4. **Access security is never late**: closed ports, login, secrets, and limits on code that reads outside text. It ships in the same version as the part that it protects. The protection is in the same item as that part, or in an item that the part has in its `after:` mark, directly or through other items. This order counts only for a part that is not built (an unchecked item). A checked protection satisfies the rule. A part is built and has no protection -> put its protection before the other open items. This alone is no blocker.
5. **No wait for a later version**: an item never has an `after:` mark on an item of a later version. An item with no mark waits for the item above it, so the same rule applies. The need is false -> remove the mark. Before you remove a mark, write in its place each real need that it carried through the late item, for example `(after: T-1, T-2)`. Only a part is needed early -> split the item, and put that part in the earlier version.
6. Exception: late work moves earlier when the user asks for that, or when the user does not accept the risk of a loss. Name the risk in one line and ask once, for example: "Until version 4 has the backup, a broken disk loses all your ideas. Do you accept that?" Record the answer as a decision (D-n and ADR). The decision names the work, not only a version number. Ask when you plan the late work: the question is never late, only the work is.

Move or add a chunk or an item:
- Never renumber a chunk or an item. Only its place, and the version of a chunk, change. A new version between two others -> give the later versions new numbers, in the list and in the headers.
- First look for each open item with no `after:` mark that gets another item above it. Write the mark that it has now in words: `(after: <the item above it now>)` or `(after: none)`. Without this, the move changes what it waits for.
- Do not move a checked item.

Old plan: an open chunk (`draft` or `ready`) has no version, and `## Chunks` has no `Versions: none` line. `/irs:architecture chunk N` and `/irs:ready` tell the user in one line. They offer to set the versions and the new order, and show both: the line of each version, then the chunks and items that move. The user says yes -> write them. A done chunk needs no version. The user says no -> write this line at the start of `## Chunks`: `- Versions: none (<date>, the user's choice)`. A plan with that line gets no new offer. It has no versions: apply only rule 4 (access security) of this section, for the order of its items.
