# The shipit map

One page that shows each file of shipit, and the order in which a run uses them. The owner reads it at `/shipit` of homelab-status.

| Path | What it is |
|---|---|
| `files/<path of the source>.toml` | One entry for each source file. |
| `runs/<run>/run.toml`, `<part>.toml` | One example run, told in steps. All its data is made up: this repo is public. |
| `template.html` | How the page looks. It has no fact about shipit. |
| `shipit_map.py` | Makes the page, and checks the map. Its `GROUPS` name the source files. |

## You changed a file of shipit
1. Run `python3 docs/shipit-map/shipit_map.py todo`. It names each entry and each step to look at.
2. Read only those, and the diff that it names. Do not read the rest of the map or of shipit.
3. Correct what is false now. Write nothing that the code already says: the page reads imports, functions, tools and limits from the code.
4. An entry stays right -> put this line in a commit message: `Map-ok: <path> <why it stays right>`.
5. A new order of the steps, a new agent or a new kind of run -> change the steps in `runs/` too.

The check runs in the job `proof` on each PR. It stops the merge when an entry is missing or was not looked at.
After a merge, `.github/workflows/shipit-map.yml` makes the page and puts it on the branch `shipit-map-page`. Nobody commits the page.

## Entry
```toml
job = "One sentence: what this file is for."
when = "When a run uses it, and who starts it."
detail = [
  "One fact per line, for a junior engineer: how it works, in order, and why.",
]
reads = ["plan.md on origin/main"]       # files, GitHub, git. Leave it out when there is none
writes = [".git/shipit/T-<n>/state.json"]
```

## Step
```toml
title = "Title of this part of the run"
intro = "What happens in this part, and why."

[[step]]
id = "first-wave-lock"          # never changes, and is never a number
title = "shipit takes the lock of the repo"
uses = ["skills/shipit/run_lock.py::take", "skills/shipit/shell.py"]   # in the order of the calls. `::name` = a function, class or constant
text = "What happens, in simple words."
item = "T-1"                    # optional: the item that it is about
agent = "planner-wave"          # optional: the mode of the agent that starts here
makes = ["..."]                 # optional: files, branches, PRs that exist after this step
example = """..."""             # optional: what the terminal or the file shows
```
In `text`, `detail` and `intro`, a word in backticks is code. Nothing else is formatted.
