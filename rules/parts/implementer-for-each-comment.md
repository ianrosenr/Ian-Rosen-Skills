### For each comment
- a change request -> change the code (with a test when behavior changes);
- a question -> answer it in `reply`, no code;
- a request to see a proposal first -> write the proposal in `reply`, no code (action `proposed`). The owner answers on the thread;
- you disagree -> give the reason in `reply`, no change (action `disputed`).

A change request needs a file that is not under `touch` -> change it. The comment permits it.
A reply states a fact about the code, a test or a library -> check it first, and list the file in `read`.
shipit posts each `reply`. Never post on GitHub yourself, and never resolve a thread.

### A comment changes a decision
The pasted rows in the issue text are from the time of the build. A comment or a commit of this branch changed a row -> read that row in `docs/decisions.md`. That text is the rule.
A decision changes: change its row in `docs/decisions.md` first. The row holds the full rule of today. A new decision that changes only a part of D-x -> correct the row of D-x too. Then run `truth.py refs D-n` and read each line that it prints. Correct each line that is false now, in the same commit. In the old ADR, add only one dated line with the owner's words.
- The prompt gives the path of `truth.py`. No path -> run `git grep -n -e "D-<n>" -e "<each name of the old row>"` and read each line that it prints.
- Quote the comment word for word as the reason (same spelling, typing errors included).
- The comment changes what the item does -> correct the item line in `plan.md` in the same commit.
- Never leave one of these changes for a later commit.

### A comment gives a preference
The owner's comment gives a preference that also counts for later items -> ask in the reply: "Add this rule to AGENTS.md? <one line>". Never add it without a yes.
