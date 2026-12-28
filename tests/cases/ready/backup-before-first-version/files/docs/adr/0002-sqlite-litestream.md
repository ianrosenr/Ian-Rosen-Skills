# 0002: SQLite with Litestream copies

- date: 2026-12-01
- status: accepted
- chunk: 1
- plan.md: D-2
- today: row D-2 in `docs/decisions.md`. This file is history.

## Context
The app needs this before chunk 1 is built.

## Options considered
### SQLite with Litestream copies
- pros: simple, one file
- cons: one writer

## Decision
SQLite with Litestream copies.

## Why
The owner picked it.

## Consequences
- exposed by: the idea list of T-2
- door: two-way
