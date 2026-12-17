---
name: learn
version: "1.2.1"
---

# Learn mode (read by /irs:grill, /irs:architecture, /irs:implementme and /irs:shipit)

Learn mode teaches the owner the tech and the terms behind each decision and each change. The owner reads code well. The owner does not know this tech. The notes help the owner make better decisions.

## Where it applies
- `/irs:grill` and `/irs:architecture`: notes in the chat, with each question (section "Notes in a question").
- `/irs:implementme` and `/irs:shipit`: a `## Learn` section in IMPLEMENTME.md (and so the issue) and in the PR body, only when the owner reads them: an item built by hand, or wave mode with approve-plans on.
- Wave mode with approve-plans off: no `## Learn` section in IMPLEMENTME.md or in the PR body (owner choice, 2026-12-08: learning matters most where the decisions are made).

## The flag
- Flag file: `$(git rev-parse --git-common-dir)/irs-learn`. It is inside `.git`, so it is never committed. It applies to this clone only.
- Arg `learn on` -> create the flag file. Arg `learn off` -> delete it. Then continue the skill as usual.
- Flag file exists -> learn mode is on. Else it is off. Test it with `[ -e "$(git rev-parse --git-common-dir)/irs-learn" ] && echo 'learn: on' || echo 'learn: off'`. Never test it with `ls`: a missing file exits 1, and Claude Code shows that as an error.
- Every final reply starts with one line: `learn mode: on` or `learn mode: off (turn on: learn on)`.

## Notes in a question (grill, architecture)
Before the options of a question, add one note for each tool, service, pattern or term in the question or its options that the reader does not know. Max 3 notes per question, 2-4 lines each:
- **<name>:** what it is, in one plain sentence.
- How it works, only as far as the choice depends on it.
- What each option changes for this project (cost, effort, risk, what it rules out later).
Grill is the "what": explain the ideas and terms a question uses, not technology choices. Nothing new in a question -> no note. State only facts you are sure of; else say "not checked".

## The reader
The reader is the junior software engineer in `../research/SKILL.md` section "The reader". Do not explain the basics listed there (HTTP, JSON, API, CLI, SQL, git, database, test). Do not explain language syntax or what a line of code does. The owner can read that.

## What gets a note
Each library, framework, tool, platform, protocol or tech-specific pattern that the change uses and that a junior does not know. Examples: an ORM session, a Kubernetes operator, a GitHub Actions reusable workflow, a pytest fixture scope.
- The owner knows these. Never write a note about them: FastAPI.

Max 5 notes. Put first the note that most affects a review decision. Nothing new to learn -> write `- none: this change uses only basics.`

## One note (about 4-7 lines)
- `### <name>`: what it is, in one plain sentence.
- **Here:** what this change uses it for. Name the file (IMPLEMENTME) or `file:line` (PR).
- **How it works:** the part of its behavior that this code depends on. Examples: when it runs, what it does by default, what state it keeps, what happens on failure.
- **Why this:** the decision (D-n, ADR, or approach rung) that chose it. Name the main other option and why it lost. No decision chose it -> say so.
- **Watch in review:** one or two things to check or question in this change. Example: a default that can lose data.
- **Docs:** the official docs link. Give it only if you are sure it is correct; else omit the line.

## Rules
- State only facts that the code, the repo or the docs show. Not sure how it works -> say "not checked".
- Keep each note about this change. Do not write a general tutorial.
