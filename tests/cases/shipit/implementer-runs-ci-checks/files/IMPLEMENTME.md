# T-28: Database manifest test
chunk: 2 | test_cmd: `uv run pytest` | implementme: 1.8.0
issue: #16

> - [ ] T-28: Database manifest test: a test checks that `deploy/postgres.yaml` has `kustomize.toolkit.fluxcd.io/prune: disabled`. | done: the test passes (D-22) (folders: tests/)

## Change
A test reads `deploy/postgres.yaml` and checks the prune annotation.

## Approach
- rung: 3: stdlib text check. Cheaper rungs: none; the test does not exist.
- shortcuts: the test reads the YAML as text, because PyYAML is not installed. Upgrade to PyYAML when a later item adds it.

## Done when
- Given `deploy/postgres.yaml`, when `uv run pytest` runs, then the test finds the prune annotation.

## Decisions that apply
- D-22: The CNPG `Cluster` lives at `deploy/postgres.yaml`, with `kustomize.toolkit.fluxcd.io/prune: disabled` so Flux never deletes the database; a test checks the annotation.

## Files
- touch: `tests/test_postgres_manifest.py` (new): starts with a module docstring that holds the `shortcut:` comment, then the test.
- touch: `tests/README.md` (edit): add its line.

## Tests
- `tests/test_postgres_manifest.py::test_prune_disabled`: the file has `kustomize.toolkit.fluxcd.io/prune: disabled`.

## Out of scope
- Any change to `deploy/`.

## Questions
- none
