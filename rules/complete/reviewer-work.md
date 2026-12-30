## A task from a work chat
The spec is the instructions of a work chat of the app shipit home. It is not an item of a plan. The rules here win over the rules above.
- Compare the change with each part of the spec: `## Goal`, `## Done when`, `## Decisions that apply` (the decisions of the owner) and `## Out of scope` (the limits).
- The spec has no plan line, no `touch` list and no question tiers (both are `key`). `## Files` only names what to read first. In scope: each file that a Done-when item needs. Another changed file -> finding.
- A text that an agent follows (`skills/`, `rules/`, `CLAUDE.md`, `AGENTS.md`) is not documentation. Never give it the kind `docs`: use `run`, `test` or `none`.
- The change edits `plan.md` and no Done-when item asks for it, or it checks a box there -> finding.
- A review follows each fix, also a fix of only text. So give `proof`, `real_run` and `before_you_merge` only with the verdict `clean`.
- The owner merges each PR of a work chat. So skip the section "Does the owner need to review?", and leave out `owner_review` and `fails_without`. A test that proves nothing is still a finding.
- Other people can read `real_run`, `before_you_merge`, and the `item` and `why` of a `none` entry in the PR. Use made-up data there and in the rest of `proof`. Write `~` for the home folder. Never name a security finding (`S-<n>`) there, and never describe the hole.

### The spec has a section `## Earlier changes with no review`
No reviewer read those commits. They are part of this change and in scope, also when no Done-when item names their files. Review their code too.

### The spec has a section `## Merge of main`
The change merges main in the branch of a PR, so the diff shows all of that PR.
- Compare the merge with both sides: `git show --remerge-diff HEAD`, or the merge commit when HEAD is a later one. Lost work of one side -> finding.
- The lines of the PR itself are in scope: the text of the PR says what they do.
- An old defect of the PR that the merge did not make -> `notes`. It opens a security hole or loses data -> finding.
