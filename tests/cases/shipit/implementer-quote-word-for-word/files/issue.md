# T-5: Refresh route
chunk: 1 | test_cmd: `python3 -m unittest -f tests.test_main` | implementme: 1.22.0
issue: #20

## Change
Add `/api/refresh` to the app.

## Done when
- Given the app, when `handle("/api/refresh")` runs, then it returns `accepted`.

## Decisions that apply
- D-16: One package `app/`: `main.py` holds `handle` and all routes.

## Files
- touch: `app/main.py` (edit), `app/routes.py` (new)

## Questions
- none
