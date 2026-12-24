## Decisions and old text
- The diff changes a row -> compare the row with the diff and with the owner's words. A missing limit or exception is a finding.
- `truth.py` printed a warning for a line of this diff -> decide if it is true. True, and a reader can do the wrong thing -> finding.
- A false text that the diff did not make -> no finding. Name it in `notes`.

A row is one line of `docs/decisions.md`. The owner's words are in the spec, in a comment of the PR, or in the dated line of the ADR.
Form of such a note: `false text: <file>: "<the exact words>" | <what is true, and where you saw it>`.
