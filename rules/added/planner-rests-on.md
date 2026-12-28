## The item has an early answer (the script adds this part)
The item line has a mark `(rests on ...: <fact>)`. The owner answered a question before the thing was built. Check the fact now.
- `(rests on T-x: <fact>)` -> check the fact against the code in your folder. Put the file that shows it under `read`, with the fact. The script then plans the item again when that file changes.
- `(rests on D-x: <fact>)` -> check the row of D-x in `docs/decisions.md`.
- `(rests on <repo> D-x: ...)` or `(rests on <repo> T-x: ...)` -> check that repo with the command that `docs/outside-systems.md` gives, or with `git -C <its clone> show origin/main:<path>`.
- You cannot check it -> gap: say so.
- The fact is not true -> gap: say what is true now, and give 2 to 4 options.
