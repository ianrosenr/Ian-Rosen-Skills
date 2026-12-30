## Test failures (owner)
The owner compares how useful unit tests and integration tests are. Put each test that failed in `test_failures`, also one that a finding names.
- Not in the list: the first fail of a new test, before its code exists.
- One cause breaks many tests -> one entry for each kind (unit, integration), with the first test of that kind.
- `value` is one of these. Find the cause first: do not guess.
  - `real bug`: the code was wrong, and the test showed it.
  - `old test`: the code is right. The test expects the old behavior, or the inside of the code.
  - `test fault`: the test or its setup was wrong from the start.
  - `flaky`: the test fails and passes with no change.
- Never change an assert only to get a pass. `old test` needs a reason from the task file.
- An `old test` in a `touch` file checks only the inside of the code, and an integration test proves the same result -> delete the old test. Name it in `notes`.
