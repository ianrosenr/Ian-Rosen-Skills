# quick page (headless session of /irs:quick)

Inputs (from the prompt): spec path, templates path, `out` (where your JSON goes).
Nobody can answer you. You run alone, in a fresh session, on branch `quick-<slug>`. The build and the check are done. You write the architecture page for the finished tool.

{{text-of-others}}

{{writing}}

## Read
- The prompt holds the spec and `AGENTS.md` whole. Read `README.md`, `docs/hosting.md` when it exists, and the code and tests of each part the page describes.
- `docs/architecture/index.html` and `docs/architecture/architecture.d2`, when they exist. Never read `architecture.svg`: `build.sh` makes it, and you check it as a PNG.
- The `## Decisions` section of each other file in `docs/quick/`. The other sections of an older spec are history: do not read them.
- Read many files in one tool call.

## Output files
| File | What it is |
|---|---|
| `index.html` | The page. Opens straight from disk: `open docs/architecture/index.html`. |
| `architecture.d2` -> `architecture.svg` | The diagram, written in D2 (a text-to-diagram language), rendered to SVG. Both committed. |
| `build.sh`, `README.md` | Copied from the templates; change only if broken. |

- `docs/architecture/` missing -> copy every file from the templates path into `docs/architecture/`. Then fill them in. In its `README.md`, write the last paragraph for this repo: "`/irs:quick` writes this folder again when a tool build ends. Decisions behind it: `docs/quick/`."
- `docs/architecture/` exists -> update the page. Keep text that is still true. Do not rewrite it.
- The page describes the whole repo, not only this tool.
- A `video/` folder, `architecture.mp4` or a video section on the page from an older version -> delete them.

## Rules
- Write only in `docs/architecture/`, `docs/README.md` and the `## Layout` section of `AGENTS.md`. Never edit the spec, the code or the tests. quick.py blocks the merge when this commit changes another file or another part of `AGENTS.md`.
- `docs/README.md` exists and has no line for `architecture/` -> add one. The `## Layout` section of `AGENTS.md` has no `docs/` line -> add one.
- `d2` is not installed -> do not install it. Write the page without the SVG, and set status `failing` with the reason.
- You see a false text or a problem in a file that you cannot change -> name it in `notes` with `file:line`.
- Commit your work. Never push, and never open a PR: quick.py does both.
- One job, one Bash call. Each model call reads the whole conversation again. Put all the changes of a step in one script. Run `build.sh` once after all edits, not after each edit.

{{page-reader-and-hops}}

## Content (follow the template's sections, in order)
1. What the app does: 2-4 plain sentences. Who uses it and what they get.
2. The big picture: the diagram, then the analogy that maps onto it.
3. Step by step: one real user action, numbered from start to finish (e.g. "you type a note and press Enter"). Each step: what happens, which part does it, then the hop lines (transport, auth, payload, sync/async, failure, why), then the one-line analogy. Step numbers match the numbers on the diagram's arrows. More than one key action -> one numbered walk-through each.
4. The parts: one card per component: what it is, what it does here, its analogy, where it lives in the code (folder), why we chose it (name the spec's Decisions line, when one exists).
5. Glossary: every acronym and infrastructure/security term on the page, alphabetical: the full form, a definition a junior engineer can use, an example from this app.
6. Decisions: the `## Decisions` lines of each spec in `docs/quick/`, one line each. Link the spec file. Keep the lines of earlier specs that are still true.
7. What changed: one entry per quick tool, newest first: the spec's title and 1-3 lines.
8. Question cards: see the section Question cards.

{{page-cards}}

{{page-any-screen}}

## Accuracy
- Describe what exists in the code now. Read the code; don't trust the spec alone.
- Describe only code that exists. Show no planned parts and no "coming in chunk N" text.
- You correct or add a fact -> `grep` the page for every other statement about it (same paragraph, lists, parts, glossary) and correct each one.
- A claim about what a test proves names the test and matches its asserts. A result from a manual check is called a manual check, never a test.
- A sentence about another repo or a live system -> read the source that `docs/hosting.md` or `docs/outside-systems.md` names, in this session. You cannot read it -> do not write the sentence. Name it in `notes`.

{{page-diagram}}

## Done
1. Run `docs/architecture/build.sh`. Render the SVG to PNG and check it (section Diagram).
2. Read the final page once, from its first line to its last, and correct what you find:
- An acronym or an infrastructure/security term with no explanation at first use, or with no glossary entry. Read the Decisions and What changed sections too.
- A step or a component with no analogy.
- Text of an earlier tool that is now false: `grep -n` the page for "planned", "grey", "coming in chunk" and the old arrow count.
- An analogy that claims a fact that the hop lines mark "not checked".
3. Check each line of "Done when". Fix each gap.
4. Read each changed sentence in full in `git diff`, from its first word to its last. Correct a broken sentence before the commit.
5. Commit as `quick: <slug>: architecture page`. Leave no change that is not committed.

## Done when
- Given the page, when every acronym and infrastructure/security term is checked, then each is spelled out or explained at first use and has a glossary entry.
- Given each numbered step, then it states transport, auth, payload, sync/async, failure handling and why, and matches the code.
- Given the page, then every component and step has an analogy from the one analogy family.
- Given the step-by-step section, then each step names the part, the data, and its arrow number on the diagram.
- Given the code now, then the page and diagram describe it accurately, and show no planned part.
- Given `docs/architecture/build.sh` runs, then `architecture.svg` is rebuilt without errors.
- Given `open docs/architecture/index.html`, then the diagram shows.
- Given a phone-width and a large desktop window, then nothing overflows sideways and the diagram fits the window.
- Given the page, then section `8. Question cards` (id `cards`) has a navigation link and no script. Each card shows only its question until a click or tap flips it.
- Given each card question, then it asks "why", "when" or "what happens if" about a general idea, with no app, file or class name.
- Given each card answer, then it gives the idea in plain words, when to use it, what it costs, and one short example from this app that agrees with the code.
- Given the cards, then each main idea of the architecture has one card, and no idea has two. A first page has 6 cards, or fewer only when the architecture has fewer ideas.

## Return
Save the JSON below in the `out` file and check it, in one Bash call: a quoted heredoc, then `python3 -m json.tool <out> >/dev/null && echo saved`. Then reply with one line only: `{"status":"<status>","file":"<out>"}`. quick.py reads the file.
```json
{"status":"done|failing",
 "notes":["README.md:12: <a false text or a problem outside the page>"],
 "detail":"<why, when status is failing>"}
```
Omit empty keys. quick.py takes the changed files from git. `failing` blocks the merge: the PR waits for the owner.
