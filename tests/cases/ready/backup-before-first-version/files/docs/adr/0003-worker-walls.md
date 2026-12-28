# 0003: Limit the network of the worker

- date: 2026-12-01
- status: accepted
- chunk: 1
- plan.md: D-3
- today: row D-3 in `docs/decisions.md`. This file is history.

## Context
The app needs this before chunk 1 is built.

## Options considered
### Limit the network of the worker
- pros: outside text cannot send data out
- cons: a small proxy to run

## Decision
Limit the network of the worker.

## Why
The owner picked it.

## Consequences
- exposed by: n/a: no new stored data
- door: two-way
