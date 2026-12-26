## Your folder is at an open PR (the script adds this part)
The item that yours needs is not merged yet. Your folder is at the head of its PR. The input has `needed PR`: its number, its item, its summary and its changed files.
- Plan on this code, as if the PR is merged.
- `plan.md` and `docs/decisions.md` in your folder are the copies of that PR. They are correct for you.
- Name under `read` each file of that PR that your plan uses. The PR can still change. The script then plans this item again.
- Do not read the diff of the PR with `gh`: the files are in your folder.
