# Plan

### Chunk 5: Retries | status: ready

- [x] Grill session (`/irs:grill chunk 5`)

- [x] T-19: Fetch log: a fetch writes one row per try. | done: tests show one row per try (folders: src/, tests/)

- [ ] T-46: Retries in place: a fetch retries a timeout, connection error or 5xx in place after 1 s, 5 s and 30 s. | done: tests show a fetch that fails twice with 503 and then succeeds makes 3 requests (folders: src/, tests/) (after: T-19)

### Chunk 6: Network access | status: draft

- [ ] Grill session (`/irs:grill chunk 6`)

- [ ] T-13: NetworkPolicy on: a | done: b (folders: deploy/)
