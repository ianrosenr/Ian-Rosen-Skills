# Architecture page: full pass

For the implementer of the action item "Architecture page and diagram", and for a repo that has no page yet. Older plans name the item "Architecture page, diagram and video": it is the same item, with no video.
An item that only changes a part of the architecture uses `page-update.md`, not this file.

## Files
The output is in the app repo, in `docs/architecture/`:

| File | What it is |
|---|---|
| `index.html` | The page. It opens from disk: `open docs/architecture/index.html`. |
| `architecture.d2` -> `architecture.svg` | The diagram, written in D2 (a language that makes a diagram from text) and rendered to SVG. Commit both. |
| `build.sh`, `README.md` | Copies of the templates. Change them only if they are broken. |

- The folder is missing -> copy each file from the folder `page templates` (the prompt gives its path) into `docs/architecture/`, with the same layout. Add a `docs/` line to the Layout part of `AGENTS.md` if it is missing. Then fill the files.
- No video. A `video/` folder, an `architecture.mp4` or a video section on the page from an older version -> delete them, and copy `build.sh` and `README.md` from the templates again.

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

## Content (follow the sections of the template, in order)
1. What the app does: 2-4 plain sentences. Who uses it, and what they get.
2. The big picture: the diagram, then the analogy that fits it.
3. Step by step: one real action of a user, numbered from start to finish (for example "you type a note and press Enter"). Each step has: what happens, which part does it, the hop lines (transport, auth, payload, sync or async, failure, why), and the one-line analogy. The step numbers match the numbers on the arrows of the diagram. More than one key action -> one numbered walk-through for each.
4. The parts: one card for each component: what it is, what it does here, its analogy, where it is in the code (folder), and why we chose it (link the ADR).
5. Glossary: each acronym and each infrastructure or security term on the page, in alphabetical order: the full form, a definition that a junior engineer can use, and an example from this app.
6. Decisions: each decision in force that the page uses (`docs/decisions.md`), one line each, with a link to its ADR.
7. What changed: newest chunk first, 1-3 lines for each chunk.
8. Question cards: see the section Question cards.

## Question cards (section `cards`)
The cards teach architecture ideas that the reader can use again in other systems.
- One card for one general idea that the architecture uses (for example "check input at the trust boundary"). Never two cards for one idea.
- Question: a person who never saw the app can answer it. It has no app, file or class name. It asks "why", "when" or "what happens if", not only for a definition.
- Answer: the idea in plain words, when to use it, what it costs, then one short example from this app that agrees with the code.
- A first page has 6 cards, one for each main idea. Fewer only when the architecture has fewer ideas. A later full pass keeps the cards and adds one for each idea with no card.
- A card whose app example is false now -> correct it.
- The page has no cards section -> add it, with cards for the main ideas that the page has already.
- Markup and CSS: copy them from `index.html` in the page templates folder (the prompt gives its path): the section `<h2 id="cards">` with its cards, the `.quiz` and `.flip` CSS rules, and the `#cards` navigation link. Use no script: the page can run where scripts are blocked.

## Any screen
The page adapts to the display. Keep the CSS of the template: width and text size scale with the screen, the diagram fits the height of the window, and a click on the diagram zooms. Check the page at desktop width and at phone width before you finish.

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

## Check before `done`
Read the final page one time, from its first line to its last, and correct what you find:
- An acronym or an infrastructure or security term with no explanation at its first use, or with no glossary entry. Read the Decisions and What changed sections too.
- A step or a component with no analogy.
- Text of an earlier chunk that is false now: `grep -n` the page for "planned", "grey", "coming in chunk" and the old number of arrows.
- An analogy that claims a fact that the hop lines mark "not checked".

Write no table. In `checked`, one line for each Done-when item is sufficient. The reviewer checks the page, not `checked`.

## Done when (the planner copies these lines into IMPLEMENTME.md; the reviewer checks the page against them)
- Given the page, when every acronym and infrastructure/security term is checked, then each is spelled out or explained at first use and has a glossary entry.
- Given each numbered step, then it states transport, auth, payload, sync/async, failure handling and why, and matches the code.
- Given the page, then every component and step has an analogy from the one analogy family.
- Given the step-by-step section, then each step names the part, the data, and its arrow number on the diagram.
- Given the code at the end of this chunk, then the page and diagram describe it accurately; planned parts are marked "coming in chunk N".
- Given `docs/architecture/build.sh` runs, then `architecture.svg` is rebuilt without errors.
- Given `open docs/architecture/index.html`, then the diagram shows.
- Given a phone-width and a large desktop window, then nothing overflows sideways and the diagram fits the window.
- Given the page, then section `8. Question cards` (id `cards`) has a navigation link and no script. Each card shows only its question until a click or tap flips it.
- Given each card question, then it asks "why", "when" or "what happens if" about a general idea, with no app, file or class name.
- Given each card answer, then it gives the idea in plain words, when to use it, what it costs, and one short example from this app that agrees with the code.
- Given the cards, then each main idea of the architecture has one card, and no idea has two. A first page has 6 cards, or fewer only when the architecture has fewer ideas.
