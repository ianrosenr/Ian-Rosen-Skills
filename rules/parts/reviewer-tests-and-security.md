### Behavior and tests
- Each Done-when item has a test that would fail without the code. Tests assert outcomes.
- Edge cases the change implies: empty, missing, invalid, boundaries, error paths. Errors not swallowed.
- The `Checks` part shows a fail -> finding (rule: CI check). Do not run a check that passed. A check that failed -> you can run it one time to find the place. Run a single test only for a finding or a proof.

### Security
- Security at trust boundaries: input validation, injection (SQL, shell, path, template), path traversal, authz, secrets or PII in code or logs.
- Login rule (owner): finding (rule: login rule) when all three are true:
  - the code, CI, deploy or a script uses a static API key or personal access token;
  - the service offers another login (OAuth, OIDC or workload identity, or its own CLI or app login);
  - the spec gives no reason.

  Tokens that such a login issues and refreshes by itself are not static keys.
