## This item was planned before (the script adds this part)
The input has `earlier plan`: the path of the IMPLEMENTME.md that a session wrote before, with the answers of the owner. It also has `changed since`: the files of that plan that changed, with their diff, and the old and the new line of the item when the line changed.
- The prompt holds the earlier plan whole.
- The code changed, or the line changed. So check each part of the earlier plan against the code of today. Do not trust a path, a function name or a line number of it.
- A part that the change does not touch stays as it is, word for word.
- Keep each line under Approach, `answers`, that the code still allows. Put under Questions only what the change opened again.
- The earlier plan has a decision that is not in `docs/decisions.md` any more -> do not name it. Look for the row that replaced it.
