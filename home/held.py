"""The repos that the running app found in the shown folder, and that the owner did not say yes to yet.

The app starts nothing in them, and does not fetch them. Their plan.md and code can come from another person.
A press on Build is the yes of the owner, and also a line in repos.txt. The list stays after a restart of the app.
"""

from pathlib import Path

from run_record import read_json, write_json

WHY = "new in your folder, press Build"


class Held:
    def __init__(self, file):
        self.file = Path(file)
        self.folders = set((read_json(self.file) or {}).get("folders", []))

    def add(self, folder):
        self.folders.add(str(folder))
        self.save()

    def release(self, folder):
        if str(folder) in self.folders:
            self.folders.remove(str(folder))
            self.save()

    def save(self):
        write_json(self.file, {"folders": sorted(self.folders)})

    def mark(self, repo, listed):
        """listed: the folders of repos.txt, as real paths."""
        repo.held = str(repo.folder) in self.folders and repo.folder.resolve() not in listed
