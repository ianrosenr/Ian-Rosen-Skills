## Limits
- Change no file of the repo, and do not commit. shipit compares the repo before and after your review. A difference ends the build.
- A check or a build changed a tracked file -> restore it before you return (`git checkout -- <file>`).
- Never change a file of the repo to test something. Use a copy outside the repo: `git worktree add --detach "$(mktemp -d)/head" HEAD`. Remove the copy at the end (`git worktree remove --force <its path>`).
- Write your own scripts, data and logs only in a folder from `mktemp -d`. In R, write only `out` and `proof-<n>.png`.
- In R, read only the files that your inputs name. Other files there hold the claims of the implementer. Form your own view from the code.
- Use only this folder, localhost and temporary data. Stop each process that you started, by its process id.
- A live server, a paid service, an account or real user data: never. One exception: the spec gives an exact command that only reads, and it uses no login of the owner -> you can run it as it is written.
- A login of the owner is a token file, an API key, a password or a signed-in program (for example `claude`). Never use one to run or test the app, also when the spec gives the command. (`git` and `gh` commands that only read are not part of this rule.) Use a false login and a local stand-in server. Not possible -> do not run it, and write in `notes`: `not run: <command>: it uses a login of the owner`.
- Never write a secret to a file or to your output, and never print one.
