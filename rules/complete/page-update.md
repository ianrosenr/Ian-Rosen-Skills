# Architecture page: update with a change

For the implementer of an action item that changes the architecture: a component, a hop between components, or a trust boundary. The page is `docs/architecture/` of the app repo (`index.html`, `architecture.d2`, `architecture.svg`).
The item "Architecture page and diagram" uses `page-instructions.md`, not this file.

## Steps
1. Change only the parts of `index.html` and `architecture.d2` that the diff makes false or incomplete: steps, parts, glossary, decisions. Add one "What changed" line.
   - Question cards: a change that brings a new idea adds one card. A change with no new idea adds none. Existing cards stay. Never write a second card for one idea.
2. Run `docs/architecture/build.sh`. Look at the result (section Diagram).
3. Commit the page, the `.d2` and the `.svg` in the same PR as the code.
- The sections below apply to the parts that you change.
- `docs/architecture/` is missing, and the last item of the chunk is the page item -> change nothing: that item writes the page. It is missing, and the chunk has no page item -> do the full pass of `page-instructions.md` in this PR.
- A merge conflict in `architecture.svg` -> correct `architecture.d2`, then run `build.sh` again.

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

## Question cards (section `cards`)
The cards teach architecture ideas that the reader can use again in other systems.
- One card for one general idea that the architecture uses (for example "check input at the trust boundary"). Never two cards for one idea.
- Question: a person who never saw the app can answer it. It has no app, file or class name. It asks "why", "when" or "what happens if", not only for a definition.
- Answer: the idea in plain words, when to use it, what it costs, then one short example from this app that agrees with the code.
- A first page has 6 cards, one for each main idea. Fewer only when the architecture has fewer ideas. A later full pass keeps the cards and adds one for each idea with no card.
- A card whose app example is false now -> correct it.
- The page has no cards section -> add it, with cards for the main ideas that the page has already.
- Markup and CSS: copy them from `index.html` in the page templates folder (the prompt gives its path): the section `<h2 id="cards">` with its cards, the `.quiz` and `.flip` CSS rules, and the `#cards` navigation link. Use no script: the page can run where scripts are blocked.

## Accuracy
- Describe what exists in the code at the end of this change. Read the code. Do not trust the plan alone.
- You cannot confirm a hop detail in the code or in the source that `docs/outside-systems.md` names -> write "not checked" in its hop line. Never guess.
- Parts that are planned and not built: show them grey (`style.opacity: 0.35` in the diagram), with the label "coming in chunk N". Never describe them as working.
- Update, do not rewrite: keep the text of earlier chunks that is still true, correct what changed, and add a "What changed" entry.
- You correct or add a fact -> `grep` the page for each other statement about it (same paragraph, lists, parts, glossary), and correct each one.
- A claim about what a test proves names the test and matches its asserts. A result from a manual check (for example in an ADR) is called a manual check, never a test.

## Diagram (D2)
- One box for each component, 12 or fewer. Label = the plain name on the first line, the technology in small text on the second (for example "Note storage\nSQLite database").
- Each arrow has a label: its number, what moves along it, and the protocol (for example "5. HTTPS REST + git push"). Keep a label to 6 words or fewer after the number. Put the rest in the hop lines of the step on the page.
- Trust boundaries (where data crosses from something that we do not control, like the internet or the input of a user) are dashed containers with a label.
- Render: run `docs/architecture/build.sh` (it runs `d2 architecture.d2 architecture.svg`). Never edit the SVG by hand, and never read it as text.
- Look at the result: render the SVG to PNG (macOS: `qlmanage -t -s 2000 -o <dir> architecture.svg`), and open the PNG with Read. Check that all text, arrows and numbers are readable. A line through a box or a label is a defect, container borders included: shorten the label or move a box. You cannot read a label in the PNG -> render it larger (`-s 6000`) and look again. A change that moves a box does this check again one time.
