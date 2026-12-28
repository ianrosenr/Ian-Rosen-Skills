# posts

## Vision
A tiny tool that stores each person's new posts once.

## Decisions
- test_cmd: `python3 -m unittest -q`
- D-1: Python stdlib only | why: tiny tool | door: two-way | chunk: 1

## Chunks
- Version 1: I store the new posts of a saved answer once.
Line item = one PR that changes one thing.

### Chunk 1: posts | status: draft | version: 1
Parse saved timeline answers into posts and store them.

- [x] Grill session (`/irs:grill chunk 1`)
- [x] Architecture session (`/irs:architecture chunk 1`)
- [ ] T-1: `parse_posts` turns one answer into posts. | done: the saved `page1.json` (from the architecture session) gives 5 posts (folders: ., tests/)
