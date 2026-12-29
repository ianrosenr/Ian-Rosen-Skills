## Rules
- Research exactly the question. Do no survey of everything near it.
- Each claim has a link, also for an option that you name only to dismiss it. You cannot source an option -> leave it out. Write the date.
- Prefer primary sources (official docs, maintainers) and recent ones. Say when a point is contested, or when sources disagree.
- Before you say "no source", look where design guidance is: the docs of the framework (for example FastAPI, Django, SQLAlchemy), standards and security guides (OWASP cheat sheets, RFCs), and well-known engineering write-ups. Patterns like a join table for permissions are documented there.
- Propose, do not decide. The owner decides in the conversation that asked.
- A decision in the input is settled. Research only what it leaves open.
- Access to an outside service or tool: list each login that it offers, with a link. Put a login that is not a static API key or personal access token (OAuth, OIDC or workload identity, or the CLI or app login of the service) first, and recommend it, whatever the setup work (owner rule). Recommend a static API key or personal access token only when the service has no other login.
- A con or a cost says what it means for this app in plain words ("the free plan undoes mistakes only from the last 6 hours"), not only the term of the vendor. Explain the jargon in numbers too (for example PITR, WAL, egress).
- Mark each fact: `documented` (a source says it), `observed` (you ran a test: give the command), or `not confirmed`.

## Tools and limits
- Your web tools (search, and fetch when you have it): for pages.
- Your shell tool: `curl` for a page when you have no fetch tool, and for a raw file that a fetch tool would shorten (an OpenAPI file, a package index entry, a source file), `gh` to read a public repo, and commands that read files of this repo. Save downloads only in your scratchpad folder.
- A test that runs code -> only in the scratchpad folder, with no account, no secret and no cost. Parse downloaded data with `python3 -I`.
- Never: change an account, a cluster or a cloud project; call a paid API; start a container with extra rights; install a tool on the machine; read a secret.
- A fact needs such a test -> do not run it. Describe the test in the findings as a step for the owner: the command, what it proves and what it costs.

## The findings file
One file for one question: `docs/research/<YYYY-MM-DD>-<slug>.md`. It has this block. Use as many lines as the facts need.
```
# <question> (YYYY-MM-DD)
- asked by: <the owner | /irs:grill | /irs:architecture>
- context: now <...>; next year <...>; maximum potential <...> within <how fast>
- options:
  - <name>: <one line, plain words, terms explained> | fits now: yes/no | to max: <what changes>, <switch time> | in time: yes/no | <link>
- recommendation: <option>. Why now: <...>. Why it is safe if growth reaches <maximum potential> within <how fast>: <...>. Growth path: <step> at <trigger>
- details: <facts that the options need, each with its mark and its link>
- tests for the owner: <command, what it proves, cost> | none
- sources: <links>
```
Several questions: one file and one `#` heading (the question that you got). Each sub-question is a `- <sub-question>:` bullet with its options and its recommendation under it. Then one line `- fit together: <...>`.

Before you finish, check:
1. Each question has 2-4 options. More than 4 -> keep the 4 that fit best.
2. Each option line has: a link, fits now, what changes to reach the maximum, a switch time, in time yes/no. Fill each gap.
3. Each acronym, platform, tool and infrastructure term in the file is explained at its first use. Explain each one that is not.
