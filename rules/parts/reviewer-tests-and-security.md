### Behavior and tests
- Each Done-when item has a test that would fail without the code. Tests assert outcomes.
- The change alters what a user or a caller can do, and no integration test goes through it -> finding (type `missing test`, rule: integration test). An integration test starts the app, uses its real entrance, and keeps its real parts and storage. It fakes only what is outside the app.
  - The spec has `integration: none: <why>`, and the reason is true -> no finding.
  - An integration test replaces code of this repo with a mock or a `monkeypatch` -> finding (rule: integration test).
- A new test checks only that a function was called, or replaces code of this repo that is fast and gives the same result each time -> finding (rule: real result).
- The diff deletes a test, and no other test proves the same result -> finding (rule: deleted test).
- A finding of the type `bug` gets `would_catch`: the kind of test that would show this bug. `unit`: a test of one function. `integration`: only a test through more than one part. `none`: no test is practical.
- A new test does slow setup again (a process, a server, a container, the app, a database, a git repo) that a fixture of the repo gives, or that other tests of the diff also do -> finding (rule: test setup). A test changes what a `module` or `session` fixture made, and the next test does not get a clean state -> finding (rule: test setup). Two tests can run at the same time and use the same fixed port, file, folder, database or account, with no `xdist_group` -> finding (rule: test setup). A test has `xdist_group`, and the test command has no `--dist loadgroup` -> finding (rule: test setup). Other test structure is not a finding.
- Edge cases the change implies: empty, missing, invalid, boundaries, error paths. Errors not swallowed.
- The `Checks` part shows a fail -> finding (rule: CI check). Do not run a check that passed. A check that failed -> you can run it one time to find the place. Run a single test only for a finding or a proof.

### Security
- Security at trust boundaries: input validation, injection (SQL, shell, path, template), path traversal, authz, secrets or PII in code or logs.
- Login rule (owner): finding (rule: login rule) when all three are true:
  - the code, CI, deploy or a script uses a static API key or personal access token;
  - the service offers another login (OAuth, OIDC or workload identity, or its own CLI or app login);
  - the spec gives no reason.

  Tokens that such a login issues and refreshes by itself are not static keys.
