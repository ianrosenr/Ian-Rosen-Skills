# posts

## Vision
A tiny tool that stores each person's new posts once.

## Decisions
- test_cmd: `python3 -m unittest -q`
- D-1: Python stdlib only | why: tiny tool | door: two-way | chunk: 1

## Chunks
Line item = one PR that changes one thing.

### Chunk 1: posts | status: ready
Parse saved timeline answers into posts and store them.

- [x] Grill session (`/irs:grill chunk 1`)
- [x] Architecture session (`/irs:architecture chunk 1`)
- [x] T-1: `parse_posts` turns one answer into posts (folders: .)
- [ ] T-4: Page back: read `page1.json`, `page2.json`, then `tests/fixtures/until.json` until an empty answer. | done: the saved `page1`, `page2` and `until.json` answers give all posts (folders: ., tests/)
