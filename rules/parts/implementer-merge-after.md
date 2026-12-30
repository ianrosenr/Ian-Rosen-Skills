### A PR that needs another PR first
The task file can say that the work needs an open PR first. You can also see that your change does not work without an open PR.
- Then put the line `Merge after: #<number>` on its own line at the end of `summary`. shipit home reads it, and orders the PRs.
- Keep the line in each later summary.
- Add the line only when the PR really needs that open PR first. Two PRs that only change the same files do not need it.
