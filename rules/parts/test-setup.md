## Test setup
- A fixture, a factory function or a helper of the repo already gives the setup -> use it. Do not write the same setup again.
- Two or more of your tests need the same new setup -> write it one time, as a fixture or a factory function in the test file.
- Slow setup starts a process, a server, a container or the app, or makes a database or a git repo. Do slow setup one time:
  - No test changes what it makes -> give the fixture the scope `module` or `session`.
  - A test changes it -> make the slow part one time in a wider fixture. Give each test a new copy or a clean state (copy the folder, empty the tables).
  - Not sure that no test changes it -> keep the scope `function`.
- No test depends on the order of the tests, or on what another test left.
- Do not wait a fixed time with `sleep`. Wait for the condition, with a time limit.
- A fixture stops each server and process that it starts. The stop is fast: `serve_forever(poll_interval=0.01)`.
