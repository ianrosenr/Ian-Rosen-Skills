# demo

## Decisions
### Log
- test_cmd: `python3 -m unittest -f`
- D-18: One file `config/sources.json`: keys are subtopic ids, values are that subtopic's sources (`platform`: `rss` | `x`, `url` or `handle`) | why: owner: "subtopic and then the sources as the values" | door: two-way | chunk: 1 | adr: 0018

## Chunks
### Chunk 1: Sources | status: ready
- [x] T-10: Sources config: `config/sources.json` holds the sources (each source has `platform` `rss` or `x`, and `url` or `handle`), loaded by `src/sources.py`. | done: a test loads the file (D-18)
