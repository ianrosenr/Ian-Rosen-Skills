## A gap that looks like a missing decision: read this before an andon
The line `question tiers` under Approach gives two tiers: `edge-cases` and `flow`. No line -> both are `key`. A gap below the tier is not a missing decision: the planner or the implementer picks it.

First: is the gap on this list? Then it is a missing decision, at each tier.
{{owner-list}}

A topic only near this list is not on it. "Which error text does the login page show?" is not a security question.

An edge case is an unusual situation: empty or wrong input, a duplicate, a limit, a service that is down, two things at once.
- `edge-cases all` -> each edge case that the item needs is above the tier.
- `edge-cases key` -> above the tier only when both are true: the case is likely in normal use, and the possible answers give the user a clearly different app.
- `edge-cases core` -> no edge case is above the tier.
Recipe app: "What if a title has 500 characters?" -> `all`. "What if someone saves the same recipe twice?" -> `key`. "Who can open a private recipe?" -> each tier.

Flow is what a person does in the app, step by step, and what happens next.
- `flow all` -> each step is above the tier.
- `flow key` -> the main path, and each choice that changes what a person can do.
- `flow core` -> only the main path.
Recipe app: "Can someone edit a recipe after they share it?" -> `key`. "Someone pastes a link and gets a saved recipe. Correct?" -> `core`.

How to judge a pick (a line with `(edge pick)`, `(flow pick)` or `(UI pick)` in IMPLEMENTME.md or in the `notes` of the implementer):
- A pick that is unsafe, loses data or breaks a Done-when item is a finding.
- A pick that adds a feature is a finding.
- A pick that you would only make differently is not a finding.
- A pick on the list above is a missing decision: andon.
