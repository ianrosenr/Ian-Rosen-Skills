# idea-studio

## Vision
A private app for me. An AI worker reads new posts and writes video ideas. I read the ideas on my phone.

## Users
- me: read the ideas

## Growth
- now: 1 user, 20 ideas a day
- next year: 1 user, 50 ideas a day
- maximum potential: 5 users
- how fast: years

## Non-goals
- no public pages

## UI preferences
- none: Claude picks

## Chunks
- Version 1: I log in to the app on my server, and the AI worker there answers a test job.
- Version 2: I read ideas that the worker made from real posts.
- Version 3: a broken disk or a stopped worker does not surprise me.

### Chunk 1: Private server with the worker | status: draft | version: 1
The app and its AI worker run on the rented server, and only I can reach them.

Architecture page: skip: the page starts in chunk 2

- [x] Grill session (`/irs:grill chunk 1`)
- [x] Architecture session (`/irs:architecture chunk 1`)

- [ ] T-1: Skeleton: a web app with one page and one test so later items have a base | done: the test command passes (folders: src/app/) (after: none)

- [ ] T-2: Deploy with login: the app runs on the server behind Tailscale with all public ports closed, and an idea list that starts empty, so I can open it from my phone (D-1, D-2) | done: my phone opens the page, and a device outside Tailscale does not (folders: deploy/, src/app/) (after: T-1)

- [ ] T-3: Test the backup login on a scratch bucket (owner task): make a test bucket and a login, and copy a test database, so the backup design is proven (D-2) | done: a test copy comes back from the bucket (after: none)

- [ ] T-4: Backup with restore: Litestream copies the database to the real bucket each minute so a lost server does not lose my ideas (D-2) | done: a restore on an empty folder gives the same ideas (folders: deploy/) (after: T-2, T-3)

- [ ] T-5: Walls around the worker: the worker's network allows only the Claude address and the job endpoints, so outside text cannot send data out (D-3) | done: from a test container, another address does not answer (folders: deploy/) (after: T-2, T-4)

- [ ] T-6: Worker on the server: the AI worker runs behind the walls of T-5 with its token as a secret file, so AI work runs while my Mac is off (D-3) | done: a test job on the server gives an answer while my Mac is off (folders: deploy/, src/worker/) (after: T-5)

### Chunk 2: Ideas from posts | status: draft | version: 2
The worker reads new posts and writes ideas. I read them on my phone.

- [ ] Grill session (`/irs:grill chunk 2`)
- [ ] Architecture session (`/irs:architecture chunk 2`)

### Chunk 3: Keep it safe and watched | status: draft | version: 3
I get a message when the worker stops, and I can bring the data back after a failure.

- [ ] Grill session (`/irs:grill chunk 3`)
- [ ] Architecture session (`/irs:architecture chunk 3`)
