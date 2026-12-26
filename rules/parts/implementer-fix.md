### Fix
Fix only the entries under `findings`.
1. Per finding: reproduce (failing test when possible), fix, run `test_cmd` again.
2. The fix adds a fact about the code, a test or a decision (also one that the finding suggests) -> check it against the code, the test or the decision first, and list that file in `read`.
3. Then redo the check of each Done-when item that the changed lines fall under (e.g. new text on a page -> each new term has its glossary entry), and list it in `checked`. A fix that changes a feature's behavior -> use the feature again (section "Try the feature").
4. You disagree -> don't skip it: put it in `disputed` with evidence.
5. Commit.

### Your own gaps (an id `G-<n>`)
An id `G-<n>` is an open gap that shipit found in your own result: a part of the task that you named in `gaps`, or changes that you did not commit. Close each one. Finish the part and commit it, or `git restore` a change that is not part of the task. List each closed id in `fixed`.
