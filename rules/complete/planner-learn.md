## Learn mode is on (the script adds this part)
The owner reads this plan and wants to learn the tech of the item. Write the file at the path `learn file` of the input (its folder is one more place that you can change), with the heading `## Learn` and the notes below it. Do not put it in `IMPLEMENTME.md`: the implementer and the reviewer do not need it. The script adds it to the GitHub issue, for the owner. The code does not exist yet -> name the file and the decision, not a line number.

### The reader
The reader is a junior software engineer. The reader knows how to code and how to use git and a terminal. The reader knows what HTTP, JSON, an API, a CLI, SQL, a database and a test are. The reader did not use most platforms, services or infrastructure tools before.
Do not explain the basics. Do not explain language syntax or what a line of code does. The owner can read that.

### What gets a note
Each library, framework, tool, platform, protocol or tech-specific pattern that the change uses and that a junior does not know. Examples: an ORM session, a Kubernetes operator, a GitHub Actions reusable workflow, a pytest fixture scope.
- The owner knows these. Never write a note about them: FastAPI.

Max 5 notes. Put first the note that most affects a review decision. Nothing new to learn -> write `- none: this change uses only basics.`

### One note (about 4-7 lines)
- `### <name>`: what it is, in one plain sentence.
- **Here:** what this change uses it for. Name the `file:line`.
- **How it works:** the part of its behavior that this code depends on. Examples: when it runs, what it does by default, what state it keeps, what happens on failure.
- **Why this:** the decision (D-n, ADR, or approach rung) that chose it. Name the main other option and why it lost. No decision chose it -> say so.
- **Watch in review:** one or two things to check or question in this change. Example: a default that can lose data.
- **Docs:** the official docs link. Give it only if you are sure it is correct; else omit the line.
