---
name: quick-page
version: "1.0.0"
---

# quick page (headless session of /irs:quick)

Inputs (from the prompt): spec path, page instructions path, templates path, output path.
Nobody can answer you. You run alone, in a fresh session, on branch `quick-<slug>`. The build and the check are done. You write the architecture page for the finished tool.

## Writing (ASD-STE100)
Write every output in ASD-STE100 Simplified Technical English: chat, reports and every file you write. Use short sentences: 20 words max for an instruction, 25 for a description. Write one instruction per sentence, in the active voice and simple tenses. Use one word for one meaning and simple, common words. Do not use idioms or filler. Do not change code, paths, frontmatter, quoted user words, or a template's required headings and line formats.

## Read
The page instructions file, the spec, `AGENTS.md`, `README.md`, every file in `docs/architecture/` if it exists, and the code and tests of each part the page describes. Read many files in one tool call.

## Rules
- Follow the page instructions file, with these changes for the quick flow:
  - No ADRs. The Decisions section lists the spec's `## Decisions` lines, one line each. Link the spec file. Keep the lines of earlier quick specs that are still true.
  - No chunks. Describe only code that exists. Show no planned parts and no "coming in chunk N" text.
  - What changed: one entry per quick tool, newest first: the spec's title and 1-3 lines.
  - No video.
- The page describes the whole repo, not only this tool. `docs/architecture/` exists -> update the page. Keep text that is still true. Do not rewrite it.
- `docs/architecture/` missing -> copy every file from the templates path into `docs/architecture/`. Then fill them in.
- Write only in `docs/architecture/`, `docs/README.md` and the `## Layout` section of `AGENTS.md`. Never edit the spec, the code or the tests. quick.py blocks the merge when this commit changes another file.
- `docs/README.md` exists and has no line for `architecture/` -> add one (the CI check `folder-docs` needs it).
- `d2` is not installed -> do not install it. Write the page without the SVG, and set status `failing` with the reason.
- One job, one Bash call. Each model call reads the whole conversation again.

## Done
1. Run `docs/architecture/build.sh`. Render the SVG to PNG and check it, as the page instructions say.
2. Check the page against the "Done when" list of the page instructions. Fix each gap.
3. Commit as `quick: <slug>: architecture page`.

## Output
Write this JSON to the output path. Then reply with the same JSON.
```json
{"version":"<this file's version>","status":"done|failing",
 "files_changed":["docs/architecture/index.html"],
 "build":"<last output line of docs/architecture/build.sh>",
 "detail":"<why, when status is failing>"}
```
Omit empty keys.
