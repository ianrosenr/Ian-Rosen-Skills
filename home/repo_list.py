"""The button "Add repo": check the folder that the owner typed, and write it on a new line of repos.txt."""

from pathlib import Path

import repos


def add(text, file, root, have):
    """text: what the owner typed. have: the folders of the repos that the app has. Return the folder, or raise ValueError with the reason for the owner."""
    text = text.strip()
    if "\n" in text or "\r" in text:
        raise ValueError("Write one folder, on one line")
    if not text.startswith(("/", "~")):
        raise ValueError("Write the full path of the folder. It starts with / or ~")
    try:
        folder = Path(text).expanduser().resolve()
        if not folder.is_dir():
            raise ValueError(f"No folder {text}")
        if (folder / ".git").is_file():
            raise ValueError(f"{folder} is a worktree, not the main folder of a repo. Add the main folder")
        if not (folder / ".git").is_dir():
            raise ValueError(f"{folder} is not a git repo")
        next(folder.iterdir(), None)
    except RuntimeError as e:  # ~name, and no user has this name
        raise ValueError(f"No folder {text}") from e
    except OSError as e:
        raise ValueError(f"The app cannot read {text}: {e.strerror}") from e
    line = folder  # what the file gets. folder: the name of the repo in the app, which can be a link
    for other in [*have, *repos.find_repos(root, file)]:
        if other.exists() and other.samefile(folder):  # the same folder, also typed with other capital letters
            if repos.same_as(other, repos.listed(file)) or repos.has_plan(other):
                raise ValueError(f"{other.name} is already there")
            folder, line = other, other.resolve()  # the app only looks there. The line makes it work
            break
        if other.name == folder.name:
            raise ValueError(f"Another repo has the folder name {folder.name}: {other}. Two repos with one folder name cannot both show")
    old = file.read_bytes() if file.exists() else b""
    file.parent.mkdir(parents=True, exist_ok=True)
    with file.open("ab") as out:  # it only adds: the lines and the comments of the owner stay
        out.write((b"\n" if old and not old.endswith(b"\n") else b"") + f"{line}\n".encode())
    return folder
