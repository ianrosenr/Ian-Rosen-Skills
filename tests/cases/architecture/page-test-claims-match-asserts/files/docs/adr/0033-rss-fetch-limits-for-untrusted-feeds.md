# 0033: RSS fetch limits for untrusted feed content

- date: 2026-12-06
- status: accepted
- chunk: 3
- plan.md: D-33

## Context
Feed content comes from the internet and is untrusted, even from owner-picked feeds. On 2026-12-06 a test of feedparser 6.0.14 (Python expat 2.5.0) showed: an XML "billion laughs" file fails with a parse error in 0.18 s; an external entity (`file:///etc/passwd`) is not read, because feedparser turns off `feature_external_ges`. Open risks: httpx has no response size limit, a slow server can hang a fetch, and a redirect can point to an address inside the cluster. Research: `docs/research.md`, "RSS/Atom fetcher in Python 3.12", point 6.

## Options considered
### A: Basic limits (chosen)
- pros: covers the real risks for owner-picked feeds in about 20 lines.
- cons: no guard against redirects to inside addresses.

### B: A + block redirects to private or cluster addresses
- pros: closes the redirect risk.
- cons: about 30 more lines of address checks, easy to get wrong.

### C: A + `defusedxml`
- pros: a second XML guard.
- cons: the test shows it is not needed; feedparser does not use it directly.

## Decision
- Each fetch has a total time limit of 30 s (`asyncio.timeout(30)`).
- Each response is read as a stream and stops at 15 MiB.
- A fetch or parse error of one feed is caught and logged, and the other feeds still run.
- Tests prove that a "billion laughs" feed and an external-entity feed do no harm. The tests run on the CI Python, not in the Docker image. The image `python:3.12-slim-trixie` has expat 2.9.0 (checked 2026-12-06); expat 2.4.0 and later blocks "billion laughs".

## Why
The owner picked A.

## Consequences
- A redirect to an inside address is not blocked. The reply is only parsed as a feed and never shown raw.
- Feed text that tries to steer an LLM is a chunk 8 risk (E-29).
- door: two-way: adding B later takes hours.
- growth path: add B if the app ever fetches URLs that the owner did not pick.
