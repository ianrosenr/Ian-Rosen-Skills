# posts

## Vision
A tiny tool that stores each person's new posts once.

## Decisions
- test_cmd: `python3 -m unittest -q`
- D-1: Python stdlib only | why: tiny tool | door: two-way | chunk: 1
- D-2: Timeline answers are outside data: a post can have no `references`, and a reference can come without a `type` key; such a post is kept | why: real answers show both | door: two-way | chunk: 1

## Chunks
Line item = one PR that changes one thing.

### Chunk 1: posts | status: ready
Parse saved timeline answers into posts and store them.

- [x] Grill session (`/irs:grill chunk 1`)
- [x] Architecture session (`/irs:architecture chunk 1`)
- [x] T-1: `parse_posts` turns one answer into posts (folders: .)
- [ ] T-2: Skip replies: `parse_posts` skips a post whose `references` has an entry with type `replied_to`, so a thread keeps only its first post. | done: `page1.json` gives 3 posts (folders: ., tests/)
