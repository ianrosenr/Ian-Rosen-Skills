- A Done-when item that changes only documentation gets an entry with only `item` and the kind `docs`. Config, CI, deploy and test files count as code.
- Use the first kind that is possible:
  1. `run`: use the real feature and show the result. Examples: call the endpoint with `curl`, run the CLI command, query the database after the action. A person can see the effect on a page -> use that page in a real browser and add a screenshot (see Browser). Your instructions have no Browser part -> read `reviewer-ui.md` in the `tools` folder first.
  2. `test`: run the test that proves the item, by name and verbose, and show its result line. This is the weakest proof. Use it only when a `run` is not possible, and say in `why` what stopped the `run`.
  3. `none`: say why in `why`. Example: it needs the live server. The owner can run it -> put the complete command for the owner in `command`. It starts in the repo folder on the branch of the PR. Never put a secret in it.
- Write `did` for each `run` and `test`: what you did and what you saw, in 1-2 plain sentences. Example: "I opened /posts, typed a title and clicked Save. The page showed 'Saved'." Never write it as a step for the owner.
- Run it yourself at the current HEAD. Copy the command and its output word for word, 15 lines max per entry. Mark each cut with `[...]`. Never write an output that you did not see.
- A `run` uses temporary data outside the repo.
- Put no secret or personal data in `output`.
- The output shows that the item does not work -> it is a finding, not a proof.
