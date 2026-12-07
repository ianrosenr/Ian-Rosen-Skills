# Architecture page: instructions

For the line item "Architecture page, diagram and video for chunk N". Output lives in the app repo at `docs/architecture/`:

| File | What it is |
|---|---|
| `index.html` | The page. Opens straight from disk: `open docs/architecture/index.html`. |
| `architecture.d2` -> `architecture.svg` | The diagram, written in D2 (a text-to-diagram language), rendered to SVG. Both committed. |
| `video/scenes.py` -> `architecture.mp4` | The video, written as a Manim scene with Kokoro narration. Both committed; `video/media/` is not. |
| `video/narrate.py`, `build.sh`, `README.md` | Copied from the templates; change only if broken. |

First time (folder missing): copy every file from this directory's `templates/` into `docs/architecture/` keeping the layout, add a `docs/` line to AGENTS.md Layout if missing, then fill them in.

## The reader: a junior software engineer
Knows how to code, use git and a terminal, and what HTTP, JSON, an API and a CLI are. Doesn't yet know infrastructure, security or distributed-systems details. Explain those properly; don't explain the basics.
- Spell out every acronym the first time it appears in each section and in the narration ("OCI (Open Container Initiative)"). Skip only the ones every junior knows: HTTP, URL, JSON, API, CLI, git.
- Explain every infrastructure or security term on first use (container registry, reconcile loop, installation token, certificate pinning...). Each one gets a glossary entry.
- One analogy family for the whole app, chosen once and reused in the page and the video. Keep analogies to one line: they anchor the idea, the protocol detail carries it.
- Short sentences. No "simply", "just", "obviously".

## How each hop works (the core of the page)
For every numbered step, say how the two parts actually talk, in this order, one short line each:
- Transport: subprocess + stdin/stdout, HTTPS REST, git over HTTPS or SSH, SSH command, a polling loop...
- Auth: what proves who's calling (OAuth token, API token header, SSH key, short-lived app token, none) and where the secret lives.
- Payload: what is sent and what comes back (JSON shape, file, artifact, exit code).
- Sync or async: does the caller wait, poll a task id, or does the other side pull on its own schedule?
- Failure: what happens on timeout or error (retry with backoff, step marked failed, re-run resumes).
- Why this protocol: one line on the trade-off that made it the choice (link the ADR).
Pull vs push, trust boundaries and where plaintext secrets exist (and for how long) are worth calling out every time they apply.

## Content (follow the template's sections, in order)
1. What the app does: 2-4 plain sentences. Who uses it and what they get.
2. The big picture: the diagram, then the analogy that maps onto it.
3. The video.
4. Step by step: one real user action, numbered from start to finish (e.g. "you type a note and press Enter"). Each step: what happens, which part does it, then the hop lines (transport, auth, payload, sync/async, failure, why), then the one-line analogy. Step numbers match the numbers on the diagram's arrows. More than one key action -> one numbered walk-through each.
5. The parts: one card per component: what it is, what it does here, its analogy, where it lives in the code (folder), why we chose it (link the ADR).
6. Glossary: every acronym and infrastructure/security term on the page, alphabetical: the full form, a definition a junior engineer can use, an example from this app.
7. Decisions: every ADR in `docs/adr/`, one line each, linked.
8. What changed: newest chunk first, 1-3 lines per chunk.

## Any screen
The page adapts to the display: keep the template's CSS (width and text size scale with the screen, diagram and video fit the window height, click the diagram to zoom). Check it at desktop and phone width before done.

## Accuracy
- Describe what exists in the code at the end of this chunk. Read the code; don't trust the plan alone.
- Parts that are planned but not built: show them greyed out, labeled "coming in chunk N". Never describe them as working.
- Update, don't rewrite: keep earlier chunks' explanations that are still true, fix what changed, add a "What changed" entry.
- A claim about what a test proves names the test and matches its asserts. A result from a manual check (for example in an ADR) is called a manual check, never a test.

## Diagram (D2)
- One box per component, 12 or fewer. Label = plain name on the first line, technology in small text on the second (e.g. "Note storage\nSQLite database").
- Every arrow labeled with its number, what moves along it and the protocol (e.g. "5. HTTPS REST + git push"). Keep a label to 6 words or fewer after the number. Put the rest in the step's hop lines on the page.
- Trust boundaries (where data crosses from something we don't control, like the internet or a user's input) are dashed containers, labeled.
- Planned parts: `style.opacity: 0.35` and "(chunk N)" in the label.
- Render: `d2 architecture.d2 architecture.svg` (build.sh does this). Render the SVG to PNG (macOS: `qlmanage -t -s 2000 -o <dir> architecture.svg`) and open the PNG with Read. Check that all text, arrows and numbers are readable. A line through a box or a label is a defect, container borders included. Shorten the label or move a box. A change that moves a box redoes this check on a new render.

## Video (Manim + Kokoro)
- No length limit: the video is as long as the steps need. Cut repeated words, never steps. Same steps, same analogy, same words as the page. Acronyms spelled out aloud. On each hop, name the transport and auth as the dot travels it.
- Structure: what the app does -> build the diagram up one part at a time (each part appears as the narration explains it) -> walk the numbered steps with a moving dot or highlight -> recap in one sentence.
- One idea per narration line. Each `self.say(...)` returns its length; give animations that run time so picture and voice stay in sync.
- Shapes and labels only; no clip art. Text at least 24pt. Plain-name labels match the diagram.
- Manim has no layout engine: it draws exactly where the script says. Use the template's `link()` (edge-to-edge arrows) and `fit()` (scale to frame) helpers. Before the full build, render the last frame (`manim -s -ql scenes.py Architecture` in `video/`) and look at it: nothing off-frame, no boxes touching, no arrow crossing a box or landing on a corner, every label readable. Fix and re-check before building.
- Render: `docs/architecture/build.sh` (needs `brew install d2 cairo pango pkgconf espeak-ng` and uv; first run downloads the voice model).

## Checks (the implementer writes them in `checked`)
- Terms item ("every acronym and infrastructure/security term"): a term table. One row per acronym and infrastructure/security term in the page and the narration: term, first-use line (`index.html:N`), glossary line. Find terms by reading every line, not from memory.
- Analogy item ("every component and step has an analogy"): a step table. One row per step and per component: page analogy, narration analogy (`scenes.py:N`). Quote the analogy words in each cell.
- Accuracy item ("describe it accurately"): an accuracy table. One row per rule, with the `file:N` of each break you fixed: every narration acronym spelled with spaces ("T L S"); each video box name equals its diagram label; the glossary in alphabetical order; no analogy claims a fact that the hop lines mark "not checked"; no earlier-chunk text that is now false (`grep -n` the page for "planned", "grey", "coming in chunk", the old arrow count).
- Write the tables last, after all edits. Take each line number from `grep -n` on the final files, never from memory.
- A blank cell is a defect. Fix it, also in text from an earlier chunk, then fill the cell. Never return `done` with a blank cell. After any later edit to the page or the narration, redo all tables.

## Done when (copy these into IMPLEMENTME.md)
- Given the page, when every acronym and infrastructure/security term is checked, then each is spelled out or explained at first use and has a glossary entry.
- Given each numbered step, then it states transport, auth, payload, sync/async, failure handling and why, and matches the code.
- Given the page and video, then every component and step has an analogy from the one analogy family.
- Given the step-by-step section, then each step names the part, the data, and its arrow number on the diagram.
- Given the code at the end of this chunk, then the page, diagram and video describe it accurately; planned parts are marked "coming in chunk N".
- Given `docs/architecture/build.sh` runs, then `architecture.svg` and `architecture.mp4` are rebuilt without errors and the video has narration audio.
- Given `open docs/architecture/index.html`, then the diagram shows and the video plays.
- Given a phone-width and a large desktop window, then nothing overflows sideways and the diagram and video fit the window.
- Given the video's frames, then nothing is off-frame, no boxes touch, and no arrow crosses a box.
