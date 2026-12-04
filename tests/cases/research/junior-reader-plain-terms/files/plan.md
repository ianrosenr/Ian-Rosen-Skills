# feed-keeper

## Vision
Fetches a few RSS feeds each day and keeps the new posts in a database. A JSON API serves them.

## Users
- The owner only.

## Hosting
Homelab: one k3s VM, private (Tailscale only). The shared Helm chart can mount a disk (PVC) and back up a SQLite file with Litestream to Backblaze B2.

## Growth
- now: 10 feeds, ~300 posts a month
- next year: 50 feeds
- maximum potential: 200 feeds, one app
- how fast: 2-3 years

## Decisions
- test_cmd: `uv run pytest -q`
- D-1: Python 3.12, FastAPI | why: owner knows it | door: two-way | chunk: 1

## Chunks
### Chunk 2: post store | status: draft
- needs: architecture
- to figure out:
  - where the database runs and how it is backed up
