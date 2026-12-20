<!-- plan.md: the source of truth for this repo. /irs:grill and /irs:architecture write it; /irs:ready opens a plan PR with it; each /irs:shipit PR checks off its action item.
     IDs: D-n decisions, T-n action items, E-n questions. Never renumber; deleted IDs stay retired.
     Brain dumps: docs/brain-dump.md. Research: docs/research.md. Decision records: docs/adr/. Decision log: docs/decisions-log.md. -->
# <app name>

## Vision
<what it is, for whom, why, and what it must do, in the user's words>

## Users
- <who: what they need from it>

## Hosting
<where it runs, who can reach it>

## Growth
- now: <users, data, load at launch>
- next year: <realistic>
- maximum potential: <the most it could become if it takes off: users, data, load, features>
- how fast: <how quickly it could get there, e.g. "weeks, if a post goes viral">
<Architecture builds the simplest thing that fits now and can reach the maximum potential in time.>

## Non-goals
- <not building>

## UI preferences
- <strong UI preferences, in the user's words; else "none: Claude picks">

## Done so far
- <what already exists, e.g. a starter app; "nothing yet" if empty>

## Research
In `docs/research.md`.

## Decisions
<written by /irs:architecture; each decision also has an ADR in docs/adr/. Always a mermaid diagram of how decisions relate, then the In force table. The Log (one line per decision, with its why and its history) is in `docs/decisions-log.md`, not here. Every architecture session updates all three.>

### Decision map
Grey = replaced (history only). Thick arrow = replaced by. Labeled dashed = amends. Plain dashed = builds on.

```mermaid
flowchart LR
  %% one subgraph per area; one node per decision: D1["D-1 <short>"]
  %% replaced: Dold ==>|replaced by| Dnew ; amends: Da -.->|amends| Db ; builds on: Da -.-> Db
  classDef old fill:#eee,stroke:#bbb,color:#999
```

### In force
| Area | Decision | In short | Replaces / amends |
|---|---|---|---|

- test_cmd: `<one command that runs all tests from repo root>`

## Chunks
<written by the first /irs:architecture session; action items filled in by each chunk's /irs:grill and /irs:architecture sessions>
Chunk = one capability the user can see or check when it is done (a component, an integration, one decision, or the first release). One grill and one architecture session settle it. 2-10 action items build it (owner tasks not counted), so the user can review its plan commit (plan.md and ADRs) in about one hour. One item -> merge into a related chunk next to it, except a decision chunk, a new-repo chunk or the first release. Two unrelated capabilities or more than 10 items -> split.
Walking skeleton = production-quality code with bare-bones scope: the smallest end-to-end version that shows how the app looks and feels. Not throwaway: tests, error handling and security are real. Cut scope, never quality.
Action item = one PR that delivers one feature end to end, e.g. a field stored and returned by the API. Aim for 200 or fewer changed lines (tests counted; fixtures, lock files and generated files not): reviews find the most defects there. Split an item only above about 400 changed lines, or for two parts of the code that do not depend on each other. Never split one feature into a store item and a return item.
Item order and waves: `(after: T-a, T-b)` at the end of an item line names the items it needs; `(after: none)` = it needs none. No mark = after the item above it in plan.md. /irs:shipit builds at the same time each item whose `after:` items are checked on main (a wave), one PR each. A blank line separates two item lines, so parallel PRs that check off items do not conflict. An item built in another repo ends with `(repo: <name>)`; an owner task has `(owner task)` in its name. `(rests on T-a: <fact>)` after the `after:` mark = the user gave an answer before T-a was built; the planning session of the item checks the fact (D-a: a decision that can change).
Architecture page: each chunk has the line `Architecture page: rework` or `Architecture page: skip: <why>`, set by its /irs:architecture session. Rework only for a larger change: a component added or removed (service, database, queue, outside service), a hop between components added or changed, or a new trust boundary. Each PR that makes such a change also updates an existing page in the same PR. Rework -> the chunk's last item checks and completes all of `docs/architecture/` (page and diagram, no video). Skip -> no page item.
Chunk status: draft -> ready (user, via /irs:ready) -> done (the next /irs:ready, once every item is checked).
Done chunk: the next /irs:ready shortens it to its header, its description and one line per action item (`- [x] T-n: <short name>`). The description says what exists now. The full item text is in git history.
A chunk built in another repo ends its header with `| repo: <name>`.

### Chunk 1: <name> | status: draft
<Description (first /irs:architecture): what this chunk is for, and what it must figure out and produce; enough for its grill and architecture sessions to write the step-by-step action items. Those sessions refine it.>

Architecture page: <rework | skip: why; set by /irs:architecture chunk 1>

Questions (for this chunk's sessions; none left before /irs:ready):
- E-1: <question>

- [ ] Grill session (`/irs:grill chunk 1`)
- [ ] Architecture session (`/irs:architecture chunk 1`)
