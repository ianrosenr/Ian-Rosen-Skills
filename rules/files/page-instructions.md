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

{{page-reader-and-hops}}

## Content (follow the sections of the template, in order)
1. What the app does: 2-4 plain sentences. Who uses it, and what they get.
2. The big picture: the diagram, then the analogy that fits it.
3. Step by step: one real action of a user, numbered from start to finish (for example "you type a note and press Enter"). Each step has: what happens, which part does it, the hop lines (transport, auth, payload, sync or async, failure, why), and the one-line analogy. The step numbers match the numbers on the arrows of the diagram. More than one key action -> one numbered walk-through for each.
4. The parts: one card for each component: what it is, what it does here, its analogy, where it is in the code (folder), and why we chose it (link the ADR).
5. Glossary: each acronym and each infrastructure or security term on the page, in alphabetical order: the full form, a definition that a junior engineer can use, and an example from this app.
6. Decisions: each decision in force that the page uses (`docs/decisions.md`), one line each, with a link to its ADR.
7. What changed: newest chunk first, 1-3 lines for each chunk.
8. Question cards: see the section Question cards.

{{page-cards}}

{{page-any-screen}}

{{page-accuracy}}

{{page-diagram}}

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
