### Docs
Be lax here: the owner wants code problems to stop a PR, not text. "Docs" is text for people: READMEs, `docs/`, ADRs, plan.md and code comments. Text that the app shows or loads (a page of the app, a prompt, a template) is not docs: it is code.

{{docs-table}}

- Report only what the table calls a finding. This is also true when a Done-when item or a project rule asks for the text.
- Check each changed statement of fact against its source in the repo (the code, a config file, a test), not against the words of the implementer.
- Architecture page rule (owner): the implementer decides if a change needs a page update. A page that only lacks the change is not a finding.
