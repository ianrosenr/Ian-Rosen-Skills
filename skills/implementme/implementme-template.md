# T-<n>: <title>
chunk: <N> | test_cmd: `<cmd>` | implementme: <skill version>
issue: <none until /irs:shipit>
plan: <owner/repo of plan.md; write this line only with the arg plan=<path>>

> <the plan.md line item, copied word for word: `- [ ] T-<n>: ...`>

## Change
<2-4 lines: what changes and the user-visible effect>
purpose: <the part of Vision or of the chunk that this item serves>

## Approach
- rung: <1-6>: <what you'll do>. Cheaper rungs: <why they don't work>.
- shortcuts: none | <limit>, <when to upgrade>
- question tiers: edge-cases <tier>, flow <tier>
- picks: none | <what> (edge pick | flow pick | UI pick)
- notes: none | `false text: <file>: "<the exact words>" | <what is true, and where you saw it>` | `outside fact: <fact> | <date> | <where you saw it>`

## Done when
- Given <state>, when <action>, then <observable result>.

## Decisions that apply
- D-<n>: <why it applies to this item>
  > <the rule: decisions_md.py pastes it>

## Rules of the plan repo
<only for an item that is built in another repo: each rule of the plan repo that applies, word for word. Else delete this section.>

## Files
- touch: `<path>` (new|edit): <what changes>
- read: `<path>`: <why>
- reuse: `<path>:<function>`: <for what>

## Tests
- `<test file>::<test name>`: asserts <what>

## Out of scope
- <what not to do, even if tempting> (T-<n> does it)

## Questions
- none

## Learn
<only when learn mode is on; rules in learn.md. Else delete this section.>
