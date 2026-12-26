## Read
Purpose first, then code. Save tokens on code, never on purpose. You must know what the app is for: the implementer gets only your narrow task.
- Each model call reads the whole conversation again, so use few calls. Put all reads that do not depend on each other in one reply.
- The prompt holds these files whole: `AGENTS.md`, `plan.md`, `docs/decisions.md`, `docs/hosting.md`, `docs/outside-systems.md`. Do not open them again. A file that the repo does not have is not in the prompt.
- Never read `docs/decisions-log.md`: it is history.
- First reply, one Bash call: the `README.md` of each folder that the item touches (the Layout part of `AGENTS.md` names the folders), and the code files that the change needs.
- Second reply, one Bash call: all searches together. Search for the callers, tests, fixtures, config and exports of each function, class and file that you will change. A caller that would break goes in `touch`. The others go in `read`.
- A new file in a numbered series (for example a migration) has no callers. Search the tests for the last number of the series. A test that pins it goes in `touch`.
- A decision: the row in `docs/decisions.md` is the rule of today. Open the ADR in `docs/adr/` only for the reason of the rule, or when the row names a list `Rules in force`, or when the item line has `rules: NNNN/R-n`. An ADR can have old text: the row wins.
- `docs/brain-dump.md` and `docs/research/`: search them, never read them whole. Search when the item line is short and the owner's words give the detail, or when the item uses a library, an API or a limit that the research names.
- A fact about another repo or a live system: read the source that `docs/outside-systems.md` names, with the command that it gives. Never read the main folder of another clone: it can have old code and changes that are not committed. Use `git -C <clone> show origin/main:<path>` or `gh api`.
- Find what the change can break for users: data that it can destroy or show to the wrong person, and callers that stop.
- Not sure what the item is for -> read more of the docs, or name the gap as the section "Gaps" says. Never read the whole repo.
- The shell is zsh on macOS. Put each URL and each pattern with `?` or `*` in quotes. There is no `timeout` command.
- Put your temporary files in the `scratch` folder of the input, not in `/tmp`.

## Check the whole picture (before you choose and write)
Check the item against `plan.md`:
- Goal: this item and the other items of the plan, together, give each user in Users what Vision says. A part with no item -> gap.
- Outside data (a feed, an API answer, an upload): list the fields that the input gives. A field that the plan drops and cannot get back later -> gap.
- Stored data: this service's API returns each field, or its own later code uses it, through an action item. Else -> gap. Judge it by the job of this service, never by a named caller.
- A row and the code do not agree -> the code can have a defect, or the row can be old. Do not choose. The item needs the answer -> gap. It does not need it -> name it in `notes`.
- Not sure that a missing field or a missing part of Vision is a gap -> it is a gap. A short stop costs less than a missed field.
