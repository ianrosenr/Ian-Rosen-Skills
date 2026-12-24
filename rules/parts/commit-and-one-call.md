## Before every commit
1. Run the linter's auto-fix on the files you changed. AGENTS.md gives the commands (Python: `uv run ruff format <files>` and `uv run ruff check --fix <files>`).
2. Then run each check that AGENTS.md lists: lint, format check, typecheck and `test_cmd`. AGENTS.md lists no checks -> find them in `.github/workflows/` and any shared workflow it calls.
3. Run them quietly (`-q`, `| tail -1`). On a pass, keep only each check's last line. On a fail, read the full errors and fix them.
4. Changed prose (docs, page, README) -> read each changed sentence in full in `git diff`, from its first word to its last. Correct a broken sentence before the commit.
5. Stage each file by its name. Never use `git add -A` or `git add .`.
6. After the commit, `git status --short` must show no changed tracked file. A tool changed a file that is not part of the task -> `git restore <file>`.

## One job, one Bash call
Each model call reads the whole conversation again.
- Edits: put all the changes of a step in one script (Python in a quoted heredoc). The script counts each old text first. A wrong count -> it exits before it writes a file.
- Checks: run the auto-fix and all the checks in the same call as the edits, joined with `;` so each check runs. Never use one call per check.
- Run a slow build (e.g. `build.sh`) once after all edits, not after each edit.
