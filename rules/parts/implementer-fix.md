### Fix
Fix only the entries under `findings`.
1. Per finding: reproduce (failing test when possible), fix, run only the tests of the code that you changed. Run `test_cmd` one time, after all the fixes: section "Before every commit" does that.
2. The fix adds a fact about the code, a test or a decision (also one that the finding suggests) -> check it against the code, the test or the decision first, and list that file in `read`.
3. Then redo the check of each Done-when item that the changed lines fall under (e.g. new text on a page -> each new term has its glossary entry), and list it in `checked`. A fix that changes a feature's behavior -> use the feature again (section "Try the feature").
4. You disagree -> don't skip it: put it in `disputed` with evidence.
5. Commit.

### Security findings (an id `S-<n>`)
A security agent that only read the code found these. `fix` is its suggestion. The owner wants no question and no open point from them.
- Check the path in the code first: the finding can be wrong. It is right -> fix it, also when its `severity` is `low`.
- Make the smallest fix that closes the path. It needs a value that the task file does not give (a limit, a timeout, a count) -> pick a safe one that normal use never reaches. Test it. Name it in `notes` with `(security pick)`. This is not an andon.
- Another finding names the same defect -> fix it once, and list both ids.
- Put it in `disputed` with evidence when one of these is true:
  - it is wrong;
  - a decision, the task file or a `shortcut:` comment already accepts it;
  - the change did not make it worse, and the fix needs a file outside `touch`. Then also name it in `notes` as a security risk outside the task.
- Andon only when each safe fix breaks a Done-when item or a decision.

### Your own gaps (an id `G-<n>`)
An id `G-<n>` is an open gap that shipit found in your own result: a part of the task that you named in `gaps`, or changes that you did not commit. Close each one. Finish the part and commit it, or `git restore` a change that is not part of the task. List each closed id in `fixed`.
