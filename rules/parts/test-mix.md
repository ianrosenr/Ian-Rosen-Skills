## Which tests to write (owner)
These rules follow the "testing trophy": write tests, not too many, mostly integration tests.
- A unit test checks one small part, for example the rule that calculates a price.
- An integration test starts the app and uses it through its real entrance: an HTTP request or a CLI command. It uses the real parts and the real storage of the app. It checks what a user or a caller sees.
- An end-to-end test uses the whole app as a user does, for example in a browser.

Choose the kind by what can go wrong:
- A change of what a user or a caller can do gets at least one integration test: the main path, from start to end. Add one for a failure that goes through more than one part.
- The path uses an earlier feature -> use that feature in the test too. Example: save the recipe with the API, then read it with the API.
- Write a unit test only for logic with many cases (parse, calculate, dates, states, limits), or for an error that you cannot cause through the entrance. Use one test with a table of cases. The table has one input that each rule refuses, and each wrong form that the input can have: empty, missing, too short, the wrong type, a value at a limit.
- Only a main path that the owner cannot lose gets an end-to-end test. An integration test can prove it -> write no end-to-end test.
- An integration test proves the result -> write no unit test for the same result.

Write each test so that it finds real bugs:
- Test a behavior, not a method. Call the code as its users do, not its private parts. A change of only the inside of the code must not break a test.
- Use the real code of this repo, also in a unit test. An integration test never replaces code of this repo with a mock or a `monkeypatch`. Storage is the same engine as in production, with temporary data.
- Fake only what is slow, random or outside the app: another service, the clock, random values. The fake gives a real sample of the answer, and also an error.
- Assert the result, not that a function was called.
- Put integration tests in `tests/integration/` and end-to-end tests in `tests/e2e/`. In another layout, put `integration` or `e2e` in the path. shipit counts them by that word. `test_cmd` runs the integration tests: no mark and no option leaves them out.
- No integration test is necessary when the change alters nothing that a user or a caller can do (documentation, a move of code). Give the reason.
