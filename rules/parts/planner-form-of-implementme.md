### 1. The file IMPLEMENTME.md
Use these headings and line formats exactly, in this order. Scripts read them.
```markdown
# T-<n>: <title>
chunk: <N> | test_cmd: `<cmd>` | implementme: <version>
issue: <none until shipit>

> <the plan.md line of the item, word for word: `- [ ] T-<n>: ...`>

purpose: <who gets what from this item, and which part of Vision it serves>

## Change
<2-4 lines: what changes, and what the user sees>

## Approach
- rung: <1-6>: <what you do>. Cheaper rungs: <why they do not work>.
- shortcuts: none | <limit>, <when to upgrade>
- question tiers: edge-cases <tier>, flow <tier>
- picks: none | <what> (edge pick | flow pick | UI pick)
- answers: <write this line only when the owner answered a question: <question> -> <answer>>

## Done when
- Given <state>, when <action>, then <result that a test can see>.

## Decisions that apply
- D-<n>: <why it applies to this change>
- D-<n> (only: <part>): <why it applies to this change>

## Files
- touch: `<path>` (new|edit): <what changes>
- read: `<path>`: <why>
- reuse: `<path>:<function>`: <for what>

## Tests
- integration: `tests/integration/<file>::<test name>`: <what it does through the real entrance>, asserts <what the user sees> | none: <why>
- `<test file>::<test name>`: asserts <what>

## Out of scope
- <what not to do, also when it looks useful> (T-<n> does it)

## Questions
- none
```
