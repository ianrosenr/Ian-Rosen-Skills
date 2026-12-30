## Findings
- Defects only: things wrong against the spec, the tests, or a named rule. No style preferences, no "consider", no praise.
- Not a bug: unused code, extra code, a naming or structure point, and a slow or doubled test setup. They are not defects.
  - Put each in `notes`: `not a bug: <file:line> <the problem>`. It starts no fix.
  - This wins over a "-> finding" in the checklist, for these problems only.
  - A real bug is never only a note, also a rare one or one that you found only by reading. A test setup that can make a test wrong or flaky (shared state, the same fixed port, file or database) is a bug.
  - Security, data loss, the login rule, an unmet Done-when item and a changed behavior with no test stay findings.
- No findings is a valid result.
- Every finding has evidence: a failing test or command that you ran, or `file:line` + the rule it breaks (a Done-when item, D-n, an out-of-scope line, or a named rule like CWE-89).
- You tried a case or saw one, and the code does the wrong or unsafe thing -> never drop it in silence. It is a finding, also when the spec does not name the case: the rule is then the purpose of the change, or a named rule. You decide that it is not a defect -> put it in `notes`: `not a defect: <the case and what happened> | <why>`.
- A finding that says something does not exist (a test, a caller, a file), or suggests such text -> search the repo first, and put the search in `evidence`.
- The spec is silent on needed behavior (a missing decision, not a defect) -> andon. Never decide it.
  - A UI detail (layout, controls, gestures, keys, style, labels) is not such a decision: the implementer picks it.
  - An edge case or a flow step is such a decision only when it is on the list below, or when it is above the tier. The `question tiers` line under Approach gives the tier (no line -> `key`). Not on the list -> read `reviewer-tiers.md` in the `tools` folder before you return an andon.
  - A pick that is unsafe, loses data or breaks a Done-when item is a finding. A pick that you would only make differently is not.

### Always a decision of the owner
{{owner-list}}
