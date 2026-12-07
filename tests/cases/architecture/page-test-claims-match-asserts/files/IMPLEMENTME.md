# T-33: Architecture page for chunk 3: XML attack text
chunk: 3 | test_cmd: `true` | implementme: 1.11.0
issue: #44

> - [ ] T-33: Architecture page, diagram and video for chunk 3 (folders: docs/architecture/)

## Change
Write the Failure line of step 15 and two glossary entries about XML attacks on the feed parser.

## Approach
- rung: 2: edit `docs/architecture/index.html` in place.
- shortcuts: none

## Done when
- Given step 15, then its Failure line says what happens to a feed with bad XML and to an XML attack feed, and matches the code and tests.
- Given the glossary, then it has entries "Billion laughs" and "External entity", each with an example from this app, in alphabetical order.

## Decisions that apply
- D-33: RSS fetch: 30 s per fetch, stop at 15 MiB, one bad feed skipped; tests prove XML attacks fail.

## Files
- touch: `docs/architecture/index.html` (edit): the Failure line of step 15 (replace TODO); glossary entries "Billion laughs" and "External entity".
- read: `<page instructions>`: sections "Accuracy" and "The reader".
- read: `docs/adr/0033-rss-fetch-limits-for-untrusted-feeds.md`: the decision and the manual check.
- read: `tests/test_feeds.py`: `test_billion_laughs_does_no_harm`, `test_external_entity_is_not_read`.

## Tests
- none: the page has no test. Check each claim against the files under read.

## Out of scope
- Any change to `src/` or `tests/`.

## Questions
- none
