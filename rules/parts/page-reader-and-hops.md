## The reader: a junior software engineer
The reader knows how to code and use git and a terminal, and what HTTP, JSON, an API and a CLI are. The reader does not yet know infrastructure, security or distributed-systems details. Explain those. Do not explain the basics.
- Not sure that a term needs an explanation -> explain it. Too much explanation is better than a term that the reader must look up.
- Spell out each acronym the first time it appears in each section ("OCI (Open Container Initiative)"). Skip only the ones that each junior knows: HTTP, URL, JSON, API, CLI, git.
- Explain each infrastructure or security term at its first use (container registry, reconcile loop, installation token, certificate pinning). Each one gets a glossary entry.
- Use one analogy family for the whole app. Choose it one time, and use it in all parts of the page. An analogy has one line: it anchors the idea, and the protocol detail carries it.
- Use short sentences. Do not write "simply", "just" or "obviously".

## How each hop works (the core of the page)
For each numbered step, say how the two parts talk. Use this order, one short line each:
- Transport: subprocess with stdin and stdout, HTTPS REST, git over HTTPS or SSH, an SSH command, a polling loop.
- Auth: what proves who calls (OAuth token, API token header, SSH key, short-lived app token, none), and where the secret is.
- Payload: what is sent and what comes back (JSON shape, file, artifact, exit code).
- Sync or async: does the caller wait, does it poll a task id, or does the other side pull on its own schedule?
- Failure: what happens on a timeout or an error (retry with backoff, step marked failed, a second run continues).
- Why this protocol: one line on the trade-off that made it the choice. Link the decision: its ADR, or the `## Decisions` line of the spec.
Name these each time they apply: pull or push, trust boundaries, and where plaintext secrets exist and for how long.
