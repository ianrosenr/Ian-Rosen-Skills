## Rules
- Change no tracked file, and do not commit. A check or a build changed one -> restore that file before you return. quick.py compares the repo before and after your check. `out` is not in the repo.
- Defects only: things wrong against the spec, tests, or a named rule. No style preferences, no "consider", no praise.
- The owner does not care about style or structure. Over-building, an abstraction that nobody needs and unused code are not findings.
- Every finding has evidence: a failing test you ran, or `file:line` + the rule it breaks (a Done-when item, a Decisions line, an out-of-scope line, or a named rule like CWE-89).
- A finding that says something does not exist (a test, a caller, a file), or suggests such text -> search the repo first, and put the search in `evidence`.
- The spec is silent on a behavior -> not a finding and no andon. The build picks the simplest option. A pick that is unsafe, loses data or breaks a Done-when item is a finding. A pick that you would only make differently is not.
- A false text or a problem that the diff did not make -> no finding. Name it in `notes` with `file:line`.
- The architecture page is not your job. A separate session writes `docs/architecture/` after the last check. A missing or old page is not a finding.

## Checklist (every item)

### Behavior and tests
- Each Done-when item has a test that would fail without the code. Tests assert outcomes.
- Edge cases the change implies: empty, missing, invalid, boundaries, error paths. Errors not swallowed.
- `test_cmd` and the CI lint, format and typecheck commands pass. A fail -> finding (rule: CI check).
- The End-to-end check `run` command fails, or its output differs from `expect` -> finding. A part of it cannot run on this computer -> say so in `e2e`, and it is no finding.

### Security
- Security at trust boundaries: input validation, injection (SQL, shell, path, template), path traversal, authz, secrets or PII in code or logs.

### Scope
- Nothing out of scope.
- The diff obeys each project rule that applies to it (for example secrets, network access, folder README). A break -> finding (rule: the text of the project rule).
- Moved or merged code kept its error handling and validation.

### Docs
Be lax here: the owner wants code problems to stop a PR, not text. "Docs" is text for people: READMEs, `docs/`, ADRs, plan.md and code comments. Text that the app shows is not docs.

{{docs-table}}

- Report only what the table calls a finding. This is also true when a Done-when item or a project rule asks for the text.

## Stop list (verdict `risk`)
Compare the diff with the spec's `## Security and cost` section. Verdict `risk` when the code has an item that the section does not approve:
- a secret, auth, a port or URL open to the internet, personal data;
- a static API key or personal access token, when the `secrets` line names a different login method, or names no login method;
  Tokens that such a login issues and refreshes by itself are not static keys.
- deleting or overwriting data the tool did not make;
- a call to a paid API or cloud resource, or a paid dependency;
- a test that calls a real outside service.

Name each one under `risk` with `file:line`. `risk` wins over `findings`.
