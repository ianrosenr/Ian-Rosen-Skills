<!-- plan.md: the source of truth for this repo. /irs:grill, /irs:research and /irs:architecture write it; /irs:ready commits it in a plan PR; each /irs:shipit PR checks off its line item.
     IDs: D-n decisions, T-n line items, E-n open questions. Never renumber; deleted IDs stay retired. Research lives in docs/research.md, decision records in docs/adr/. -->
# <app name>

## Idea
<1-3 sentences: what it is, for whom, why>

- **Who:** <each user: what they need from it>
- **How it flows:** <the steps from start to finish, and which part (service/repo) does each; filled in by /irs:architecture once parts are decided>
- **Hosting:** <where it runs, who can reach it>
- **Growth:** now <users, data, load at launch>; next year <realistic>; maximum potential <the most it could become if it takes off>; how fast <how quickly it could get there>. Architecture builds the simplest thing that fits now and can reach the maximum potential in time.
- **First release:** <what it must show>; chunks <1-N>
- **Non-goals:** <not building>

## Done so far
<work that exists before or outside this plan: research (docs/research.md), owner tasks, a starter app, other repos>

### Decisions
<written by /irs:architecture; each decision also has an ADR in docs/adr/>
- test_cmd: `<one command that runs all tests from repo root>`

## Chunks
Line item = one PR, one change, reviewable in ~15 minutes. Walking skeleton = production-quality code with bare-bones scope (tests, error handling and security are real; cut scope, never quality). Status: draft -> ready (/irs:ready) -> done. A chunk tagged `repo: <name>` belongs to another repo and moves to its plan once that repo exists.

### Chunk 1: <name> | status: draft
- needs: research, architecture

<2-4 sentences: what the user can see or do when this chunk is done, why it matters, and what the user said they want from it>

To decide: <open questions for this chunk, if any>

- user wants: <their words, added by /irs:architecture>
- [ ] T-1: <one change>
- [ ] T-2: Architecture page, diagram and video for chunk 1 (folders: docs/architecture/)

### Chunk 2: <name> | status: draft
- needs: grill, architecture

<2-4 sentences>

To decide: <question>

### Later (after the first release)
Each becomes a detailed chunk when its turn comes.
- Chunk N: <name> (needs: <...>). <one line: what and why>

## Open questions
<noted, not asked; each tagged with its chunk>
- E-1: <question or edge case> | chunk: 2
