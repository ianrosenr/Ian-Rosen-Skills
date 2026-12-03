# notes

## Vision
A tiny CLI for plain-text notes in `notes/`.

## Users
- Me: quick notes from the terminal.

## Hosting
Runs locally on my Mac. No network.

## Growth
Maybe search later. Single user.

## Non-goals
- sync between devices

## Done so far
- nothing yet

## Research
In `docs/research.md`.

## Decisions

### Decision map
```mermaid
flowchart LR
  subgraph stack[Stack]
    D1["D-1 stdlib only"]
  end
  subgraph data[Data]
    D2["D-2 notes are .md files"]
  end
  classDef old fill:#eee,stroke:#bbb,color:#999
```

### In force
| Area | Decision | In short | Replaces / amends |
|---|---|---|---|
| Stack | D-1 | Python stdlib only | |
| Data | D-2 | notes are `.md` files in `notes/` | |

### Log
- test_cmd: `python3 -m unittest -q`
- D-1: Python stdlib only, no dependencies | why: tiny tool | door: two-way | chunk: 1 | adr: 0001
- D-2: Notes are plain `.md` files in `notes/` | why: easy to read and back up | door: one-way | chunk: 1 | adr: 0002

## Chunks
Walking skeleton = production-quality code with bare-bones scope. Cut scope, never quality.
Line item = one PR that changes one thing.

### Chunk 1: list and show | status: draft
I run `notes list` and see my note names, sorted; I run `notes show <name>` and see that note.

- [x] Grill session (`/irs:grill chunk 1`)
- [x] Architecture session (`/irs:architecture chunk 1`)
- [ ] T-1: Project skeleton: package, unittest runner, CI passing (folders: ., tests/)
- [ ] T-2: `notes list` prints note names, sorted (folders: .)
- [ ] T-3: `notes show <name>` prints one note; names must match `[A-Za-z0-9_-]+` (folders: .)

### Chunk 2: search | status: draft
I search my notes by a word.

Questions (for this chunk's sessions; none left before /irs:ready):
- E-1: very long notes, page them?

- [ ] Grill session (`/irs:grill chunk 2`)
- [ ] Architecture session (`/irs:architecture chunk 2`)
