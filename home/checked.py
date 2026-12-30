"""The items that the owner checked off in the window. It only keeps them off the list: plan_tick.py checks a task in plan.md.

An owner task stays off. Another item comes back when a newer run of shipit still needs the owner, or when its state changed.
An open PR that is not a draft stays on the list: only the draft flag of GitHub takes it off "PRs". It gets no mark.
"""

import json
from pathlib import Path

from run_record import read_json


class Checked:
    def __init__(self, file):
        self.file = Path(file)
        self.marks = read_json(self.file) or {}  # card id -> what the card said

    @staticmethod
    def mark(card, folder):
        if card["state"] == "owner task":
            return "owner task"
        result = Path(folder) / ".git" / "shipit" / "wave-result.json"
        return json.dumps([card["state"], card["url"], card["detail"], result.stat().st_mtime if result.exists() else 0])

    def add(self, card, folder):
        if card.get("pr") and not card["pr"]["draft"]:
            return self.back(card["id"])  # it stays listed, and a mark would hide it when it is a draft again
        self.save({**self.marks, card["id"]: self.mark(card, folder)})

    def back(self, card_id):
        self.save({k: v for k, v in self.marks.items() if k != card_id})

    def save(self, marks):
        self.marks = marks
        self.file.write_text(json.dumps(marks, indent=1))

    def split(self, look):
        """Move the cards that the owner checked off from `cards` to `checked`."""
        off = {c["id"] for c in look["cards"] if self.marks.get(c["id"]) == self.mark(c, look["folder"])
               and not (c.get("pr") and not c["pr"]["draft"])}
        return {**look, "cards": [c for c in look["cards"] if c["id"] not in off], "checked": [{"id": c["id"], "name": c["name"]} for c in look["cards"] if c["id"] in off]}
