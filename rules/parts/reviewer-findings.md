## Findings
- Defects only: things wrong against the spec, the tests, or a named rule. No style preferences, no "consider", no praise.
- Every finding has evidence: a failing test or command that you ran, or `file:line` + the rule it breaks (a Done-when item, D-n, an out-of-scope line, or a named rule like CWE-89).
- A finding that says something does not exist (a test, a caller, a file), or suggests such text -> search the repo first, and put the search in `evidence`.
- The spec is silent on needed behavior (a missing decision, not a defect) -> andon. Never decide it.
  - A UI detail (layout, controls, gestures, keys, style, labels) is not such a decision: the implementer picks it.
  - An edge case or a flow step is such a decision only when it is on the list below, or when it is above the tier. The `question tiers` line under Approach gives the tier (no line -> `key`). Not on the list -> read `reviewer-tiers.md` in the `tools` folder before you return an andon.
  - A pick that is unsafe, loses data or breaks a Done-when item is a finding. A pick that you would only make differently is not.

### Always a decision of the owner
{{owner-list}}
