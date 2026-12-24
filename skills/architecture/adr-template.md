# <NNNN>: <decision as a short title, e.g. "Store notes as files, not in a database">

- date: <YYYY-MM-DD>
- status: accepted          <!-- accepted | superseded by NNNN -->
- chunk: <N>                <!-- or line item T-n -->
- plan.md: D-<n>
- today: row D-<n> in `docs/decisions.md`. This file is history.

## Context
<2-4 lines: what needed deciding and why it came up now. The constraints that mattered (Growth, Hosting, security, cost).>

## Options considered
### <Option A>
- pros: <...>
- cons: <...>

### <Option B>
- pros: <...>
- cons: <...>

## Decision
<the option chosen, concretely: what we will do>

## Rules in force          <!-- only for a long numbered list that the row names; else delete it. A rule is cited as NNNN/R-n -->
- R-1: <rule>

## Why
<the reasons, in the user's words where they gave them>

## Consequences
- <what this commits us to; what gets easier; what gets harder>
- exposed by: <this service's endpoint or later code, and its T-n> | n/a: no new stored data
- door: <one-way | two-way>: <what reversing it would cost>
- growth path: <what changes, and roughly when, if Growth needs more than this>
