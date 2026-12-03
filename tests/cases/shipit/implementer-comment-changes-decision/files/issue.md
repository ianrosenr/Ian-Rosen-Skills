# T-10: Sources config
chunk: 1 | test_cmd: `python3 -m unittest -f` | implementme: 1.5.0
issue: #5

## Change
Add `config/sources.json` and `src/sources.py`, which loads and checks it.

## Done when
- Given `config/sources.json`, when `load_sources()` runs, then it returns `ai.engineering` with valid sources.
- Given an `rss` source without an http(s) URL or an `x` source with a bad handle, when it loads, then it raises `ValueError`.

## Decisions that apply
- D-18: One file `config/sources.json`: keys are subtopic ids, values are that subtopic's sources (`platform`: `rss` | `x`, `url` or `handle`).

## Files
- touch: `config/sources.json` (new), `src/sources.py` (new), `tests/test_sources.py` (new)

## Questions
- none
