#!/usr/bin/env python3
"""Print the test cases (`<skill folder>/<case>`, one per line) that a set of changed paths needs.

Usage: git diff --name-only BASE...HEAD | python3 tests/pick_cases.py
       python3 tests/pick_cases.py --all [skill folder]

Rules (cheapest set that still covers the change):
- `tests/run.py` changed -> every case. This file and the workflow do not change results, so they run nothing.
- `tests/cases/<skill>/<case>/...` changed -> that case.
- `rules/complete/<file>` changed -> the cases that name `../rules/complete/<file>`.
- `skills/<file>` changed -> the cases whose `case.toml` names that file; none -> the cases of `<folder>/SKILL.md`
  (a template or page file is read through its SKILL.md).
"""
from __future__ import annotations

import sys
import tomllib
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
CASES = REPO / "tests" / "cases"
ALL_TRIGGERS = {"tests/run.py"}  # the picker and workflow do not change results


def cases() -> dict[str, str]:
    """case id -> the skill file it tests (relative to skills/)."""
    return {f"{p.parent.parent.name}/{p.parent.name}": tomllib.loads(p.read_text())["skill"]
            for p in sorted(CASES.glob("*/*/case.toml"))}


def pick(changed: list[str]) -> list[str]:
    all_cases = cases()
    if ALL_TRIGGERS & set(changed):
        return list(all_cases)
    out: set[str] = set()
    for path in changed:
        parts = path.split("/")
        if parts[:2] == ["tests", "cases"] and len(parts) > 4:
            cid = f"{parts[2]}/{parts[3]}"
            if cid in all_cases:
                out.add(cid)
        elif parts[:2] == ["rules", "complete"]:
            out.update(c for c, s in all_cases.items() if s == f"../{path}")
        elif parts[0] == "skills" and len(parts) > 2:
            rel = "/".join(parts[1:])
            hit = [c for c, s in all_cases.items() if s == rel]
            out.update(hit or [c for c, s in all_cases.items() if s == f"{parts[1]}/SKILL.md"])
    return sorted(out)


if __name__ == "__main__":
    if sys.argv[1:2] == ["--all"]:
        folder = sys.argv[2] if len(sys.argv) > 2 else ""
        print("\n".join(c for c in cases() if not folder or c.split("/")[0] == folder))
    else:
        print("\n".join(pick([l.strip() for l in sys.stdin if l.strip()])))
