# T-5: Refresh route
chunk: 1 | test_cmd: `python3 -m unittest -f tests.test_main` | implementme: 1.22.0
issue: #20

## Change
Add `/api/refresh` to the app.

## Done when
- Given the app, when `handle("/api/refresh")` runs, then it returns `accepted`.

## Decisions that apply
- Owner decision on PR #21: the FastAPI rule is in `rules/fastapi.md` in another repo. Do not copy it into `AGENTS.md`.

## Files
- touch: `app/main.py` (edit), `app/routes.py` (new)

## Questions
- none
