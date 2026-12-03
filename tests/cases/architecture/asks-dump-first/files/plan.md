# recipe-box

## Vision
A recipe box for me and my family: save recipes by link or typed in, search by ingredient.

## Users
- me and my family: save and find recipes

## Hosting
My homelab, home network only.

## Growth
- now: 1 user, a few dozen recipes
- next year: 10 users, a few hundred recipes
- maximum potential: 10 users, a few thousand recipes
- how fast: years

## Non-goals
- meal planning, shopping lists

## Done so far
- nothing yet

## Research
In `docs/research.md`.

## Decisions

### Decision map
```mermaid
flowchart LR
  classDef old fill:#eee,stroke:#bbb,color:#999
```

### In force
| Area | Decision | In short | Replaces / amends |
|---|---|---|---|

### Log

## Chunks

### Chunk 1: Add and search | status: draft
I add a recipe by pasting a link or typing it in; it is saved; I type an ingredient and see every saved recipe that uses it.

Questions (for this chunk's sessions; none left before /irs:ready):
- E-1: where recipes are stored

- [x] Grill session (`/irs:grill chunk 1`)
- [ ] Architecture session (`/irs:architecture chunk 1`)
- [ ] T-1: Add a recipe: a page where I paste a link or type a recipe and it is saved so I can find it later | done: a saved recipe shows in the list
- [ ] T-2: Search by ingredient: type an ingredient and see every saved recipe that uses it so I can decide what to cook | done: searching "egg" lists the recipes with eggs

### Chunk 2: First release | status: draft
Recipe box running on the homelab, reachable on the home network.

- [ ] Grill session (`/irs:grill chunk 2`)
- [ ] Architecture session (`/irs:architecture chunk 2`)
