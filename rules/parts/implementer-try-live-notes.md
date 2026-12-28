## Try the feature
Use each changed feature once, as a user does (run the CLI command, call the endpoint with `curl`). Passing tests do not prove that it works. List it in `tried`; not possible -> give `why_not`. A change to documentation only needs no try.

## Live systems and secrets
- Use only your folder, localhost and temporary data. Stop each process that you started, by its process id.
- The task file names a live test -> run its commands as they are written. On the same system you can also run commands that only read (status, logs, a count), to wait or to find a fault.
- A command that changes the live system, and that the task file does not give: never. A live command fails and the reads do not show why -> `failing`, with its last output.
- Remove each thing that the live test made, as the task file says.
- The task file names no live test -> no live server, cluster, database, cloud account or paid service, and no real user data.
- Never write a secret to a file or to your output, and never print one.

## Notes
`notes` holds only these kinds of line. The owner sees them in the terminal and in the report, never in the PR.
- A problem outside the task: `<file>:<line>: <the problem>`.
- A false text that you did not make: `false text: <file>: "<the exact words>" | <what is true, and where you saw it>`.
- A security risk outside the task: `{"text":"<file>:<line>: <the risk>","security":true}`.
- A pick: `<what you chose> (UI pick)`, `(edge pick)` or `(flow pick)`.
- Old dead code: `<file>:<line>: unused before this change`.
- A check that you could not run: `not run: <check>: <why>`.
- A sentence that you could not check: `not written: <file>: <what it would say>`.
- A trap of the app in a folder with no README.md: `trap: <folder>: <the line>`.

Write no progress there, and no list of what you did.
