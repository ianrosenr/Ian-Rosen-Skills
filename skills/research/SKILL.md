---
name: research
description: 'Research what it is given, sized to this app: whether an idea already exists (competitors, services to use instead of building), or the industry-standard, tried-and-tested way to do something at this app''s size and growth. Use directly (`/irs:research <question>`), after the first /irs:grill (idea check), at the start of an /irs:architecture session if the user says yes, or when the user says "research it". args: "[question | idea | chunk N]"'
model: sonnet
disable-model-invocation: true
metadata:
  version: "1.9.0"
---

# research

Research exactly what you're given; nothing more. Every finding comes with a source link and is judged against this app's size and growth.

## Writing (ASD-STE100)
Write every output in ASD-STE100 Simplified Technical English: chat, reports and every file you write. Use short sentences: 20 words max for an instruction, 25 for a description. Write one instruction per sentence, in the active voice and simple tenses. Use one word for one meaning and simple, common words. Do not use idioms or filler. Do not change code, paths, frontmatter, quoted user words, or a template's required headings and line formats.

## The reader: a junior software engineer
Knows how to code, use git and a terminal, and what HTTP, JSON, an API, a CLI and a database are. Has not used most platforms, services or infrastructure tools before. Explain those properly; don't explain the basics.
- When unsure whether a term needs an explanation, explain it. Too much explanation is better than a term the reader must look up.
- Spell out every acronym the first time it appears. Skip only the ones every junior knows: HTTP, URL, JSON, API, CLI, SQL, git.
- Explain every platform, service, tool and infrastructure or security term on first use, in plain words: what it is and what it does here (e.g. "Litestream: a helper that copies each change of the SQLite file to cloud storage"). Same for jargon in numbers (PITR, WAL, CU-h, egress).
- No bare term the reader has to look up. A word every junior knows (database, table, server, JSON, test) needs no explanation.
- A con or a cost says what it means for this app in plain words ("the free plan undoes mistakes only from the last 6 hours"), not only the vendor's term.

## Input
- The question, from the args or the calling skill. No args + no `docs/research.md` yet -> **idea check** for the whole app. `chunk N` -> idea check for that chunk's features.
- Context from repo-root `plan.md`: Users, Hosting, Growth (now, next year, maximum potential, how fast), Decisions (what's already chosen), Non-goals. A question about hosting, deployment, databases or backups: also read `ianrosenr/pipeline-templates` README.md (decisions already made). Treat each one as a Decision; research only what it leaves open. That's the yardstick at both ends: what fits now, and what can reach the maximum potential in time. No plan.md, or Growth lacks a maximum or a speed -> run directly: ask for them in one question first; called by another skill: state the size you assumed in `context` and carry on.

## Kinds of question
**Idea check** ("does this exist?")
1. Competitors: products, open-source projects and apps doing the same job for the same users. Per hit: name, link, what it does, price, how this idea differs. 3-8, most similar first. None -> say so and list what you searched.
2. Use instead of build: services, APIs and libraries (Python first) that already do a feature. Per hit: name, link, what it replaces (T-ids), cost, lock-in (one-way door?), maturity (last release, adoption). Only ones that fit Hosting and Growth.
3. Verdict: `pursue` | `pursue with changes` | `reconsider`, plus 1-2 lines why.

**How is this usually done?** (an approach, pattern, tool, or "what's normal here")
1. Standard approaches: 2-4 tried-and-tested ways, most common first. Per approach: what it is in 1-2 lines, who uses it at what scale, pros, cons, a link to an authoritative source (official docs, well-known engineering write-ups, widely used projects).
2. Fit, for each option:
   - now: does it suit the current size?
   - path to maximum potential: what has to change to get there (config, a managed service, a data migration, a rewrite), how much work, and how long the switch takes: every option gets a rough time (hours / days / weeks), even when it's a guess; say it's a guess.
   - in time? Compare that switch time with Growth's "how fast". A switch that needs a data migration or a rewrite is slow; one that's a config change or a bigger instance is fast.
3. Recommendation: the simplest approach that fits now AND can reach the maximum potential faster than the app could grow there. If the simplest one can't (e.g. viral growth in weeks, but its path is a data migration), recommend the next option up and say exactly why. Give its growth path with the trigger to act on ("move to X at ~N users"). Fit to this app's size beats popularity: most write-ups describe large teams; say so when that's why an option is out. Say clearly when the answer is "the boring default is fine".

Several questions at once (e.g. a whole chunk): the same for each, in one findings block, and check the recommendations fit together. Every question gets 2-4 sourced options even when one is clearly standard: name the alternatives with a line on why they lose here. The alternatives count toward the 4: never more than 4 options per question. Never present your own design as the only option.

Anything else (a library comparison, a limit, a protocol detail): answer the question directly, with sources, in the same shape: options, fit, recommendation.

## Rules
- Every claim has a link, including options you mention only to dismiss. An option you can't source: leave it out. Note the date.
- Prefer primary sources (official docs, maintainers) and recent ones; say when something is contested or sources disagree.
- Before saying "no source", look where design guidance lives: the framework's own docs (e.g. FastAPI, Django, SQLAlchemy), standards and security guides (OWASP cheat sheets, RFCs), and well-known engineering write-ups. Patterns like a join table for permissions are documented there.
- Propose, don't decide. The user decides in the conversation that asked.
- Stay on the question. No surveys of everything nearby.
- Access to an outside service or tool: list each login it offers, with a link. Put a login that is not a static API key or personal access token (OAuth, OIDC or workload identity, or the service's own CLI or app login) first, and recommend it, whatever the setup work (owner rule). Recommend a static API key or personal access token only when the service has no other login.

## Output
A findings block, at most ~25 lines + sources:
```
### <question> (YYYY-MM-DD)
- context: now <...>; next year <...>; maximum potential <...> within <how fast>
- options: <name>: <one line, plain words, terms explained> | fits now: yes/no | to max: <what changes>, <switch time> | in time: yes/no | <link>
- recommendation: <option>. Why now: <...>. Why it's safe if growth hits <maximum potential> within <how fast>: <...>. Growth path: <step> at <trigger>
- sources: <links>
```
Several questions: still one block with one `###` heading (the question you were given); each sub-question is a `- <sub-question>:` bullet with its options and recommendation nested under it, then one `- fit together:` line.
Idea check uses: verdict, competitors table, use-instead list, `proposed plan changes`.

Before returning, count the options of each question: 2-4. More than 4 -> keep the 4 that fit best and drop the rest. Then check every option line: link, fits now, what changes to reach the maximum, a switch time, in time yes/no. Fill any gap. Last, find every acronym, platform, tool and infrastructure term in the block: each is explained at its first use (see The reader). Explain any that is not.

## Where it goes
- Called by another skill (/irs:grill, /irs:architecture): return the findings block only; don't edit files. The caller uses it in its options and records it.
- Run directly: append the findings block to `docs/research.md` (create it with a `# Research` heading and add it to `docs/README.md` if missing). Idea check: also ask "pursue? which proposed changes to apply?" and apply only the approved ones. Next: whatever plan.md says the chunk still needs.
