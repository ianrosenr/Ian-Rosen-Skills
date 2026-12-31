### The short text of the PR
The entries of `proof` stay in a local file. The PR shows only `real_run` and `before_you_merge`. Give both with the proof.
- `real_run`: one short real use of the change, from start to end. Write for a reader who did not see the code.
  - `did`: some sentences on what was real and what you did.
  - `steps`: a table, one `{"step","result"}` for each step. A short command and its output can replace it (`command`, `output`).
  - `example`: at most one real output, when it helps.
  - Use real data and real parts (live services, a real worker) where that is possible and safe. A stand-in is not enough then.
  - Safe: writes go only to temporary data. Nothing changes real data, sends a message to a person, or costs more than a very small amount. No secret or personal data. A rule of the repo about data wins (a public repo can allow only made-up data).
  - A test is not a real run.
  - A person can see the change on a page -> give `screenshot`, or say in `why` why there is no picture.
  - The spec asks for a picture from before the change -> also give `before`: a screenshot of the same view at the commit before the change. Make it in a temporary worktree outside the repo, and remove that worktree at the end.
  - No real run was possible -> give only `{"none":"<why>","did":"<what you checked instead>"}`, and `why` for a page.
- `before_you_merge`: a list of short lines that the owner must know: migrations, deletions, known limits, and what the real run did not cover. Look at the diff first. Write that nothing is deleted only after that look. Do not add the results of kind `none`: the script adds them.
- Other people can read `real_run`, `before_you_merge`, and the `item` and `why` of a `none` entry. Never name a security finding (`S-<n>`) there, and never describe a hole, also not as a known limit. The owner must know it -> put it in `notes` as `{"text":"...","security":true}`.
