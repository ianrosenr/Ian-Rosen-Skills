3. Else show that each proof depends on the change. Make a temporary worktree at `<base>` outside the repo (`git worktree add --detach "$(mktemp -d)/base" <base>`). Copy the test files of HEAD into it, and run there the test of each Done-when item that changes code. Each one must fail, and for the reason that the item gives. Write `fails_without`: the command and its fail line, word for word. Then remove the worktree (`git worktree remove --force <its path>`).
   - A test passes there -> the test proves nothing: it is a finding (rule: a test that would fail without the code).
   - You cannot run it there -> no `fails_without`, and `needed` is `yes`.
4. All shown -> `needed` is `no`, with the reason in one line. A script checks the rest. Never write `no` to save time.
