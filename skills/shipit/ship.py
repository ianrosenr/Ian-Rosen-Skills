"""Starts shipit in the terminal of the owner. A script does each step: no agent session runs it, only the agents of the steps are sessions.

    python3 roles.py shipit [PR number] [setting value ...]     installs the newest skills, then runs this file
    python3 ship.py ...                                         runs the skills of this folder as they are

A PR number -> the agents answer the review comments of that PR (build.py).
An IMPLEMENTME.md in this folder, or a build here that stopped before its end -> that item is built (build.py).
Else a wave builds each item of plan.md that can start (wave.py).
A setting stays for this clone (settings.py). `provider <name>` stays for this Mac. Settings and no PR number -> it changes only the settings and builds nothing.

Ctrl+C one time: no new session starts, and the sessions that run come to their end. Two times: they stop now. The next start continues.
"""

import os
import re
import shlex
import subprocess
import sys
from pathlib import Path

import chunk_report
import ctrl_c
import owner_guides
import providers
import settings
import terminal
from board import Board
from roles import start_command
from run_record import can_continue, write_json
from shell import Stop, common_dir, run
from terminal import BOLD, Page
from wave import run_wave
from wave_report import PULL, guide_text, render, test_commands, test_script

HERE = Path(__file__).resolve().parent


def one_item(top, common):
    """True when this folder has the plan of one item, or a build that did not come to its end."""
    m = re.match(r"t-(\d+)-", run("git", "branch", "--show-current", cwd=top))
    return (top / "IMPLEMENTME.md").exists() or bool(m and can_continue(common / "shipit" / f"T-{m.group(1)}"))


def short(path, top):
    """The path for a command: from the folder of the owner, when that is the repo folder."""
    return str(path.relative_to(top)) if Path.cwd() == top and path.is_relative_to(top) else shlex.quote(str(path))


def wave(top, common):
    board = Board()

    def started(stop_file):
        def first():
            stop_file.touch()
            board.note("shipit starts no new session. It ends when the sessions that run are done. Press Ctrl+C again to stop them now.")

        ctrl_c.catch(first)
        page = Page(terminal.width(), terminal.color())
        page.gap()
        page.add(f"shipit · {top.name}", style=BOLD)
        page.rule()
        page.add("shipit builds until only you can continue. Ctrl+C stops it.")
        print(page.text(), flush=True)
        env = {**os.environ, "COLUMNS": str(page.columns), **({"IRS_COLOR": "1"} if page.colors else {})}
        window = [] if os.environ.get("IRS_HOME_RUN") else ["--open"]  # a run of shipit home: its window starts the sessions
        r = subprocess.run([sys.executable, str(HERE / "ahead.py"), *window], cwd=top, capture_output=True, text=True, env=env)
        page = Page(page.columns, page.colors)
        page.heading("BUILDS", BOLD)
        print(f"{(r.stdout + r.stderr).rstrip()}\n{page.text()}", flush=True)
        board.start()

    try:
        out = run_wave(board.show, started)
    finally:
        board.stop()
    reports = []
    for n in out["chunk_reports_needed"]:
        try:
            reports.append(chunk_report.write(top, out["repo"], n))
        except Exception as e:  # a report is for the daily review. It must not hide the result of the run
            reports.append(f"chunk {n}: not written: {type(e).__name__}: {e}")
    owner_guides.add(top, common, out, board.show)
    for s in out["items"]:
        if s.get("guide"):
            _, file = owner_guides.saved(common, s["item"])
            file.write_text(guide_text(s, out["titles"].get(s["item"], ""), out["repo"]))
            s["file"] = short(file, top)
        if test_commands(s.get("gaps", ())) and (pull := PULL.search(s["detail"])):
            file = common / "shipit" / f"test-{pull[2]}.sh"
            file.write_text(test_script(pull[0], s["gaps"], out["folder"]))
            s["test"] = f"zsh {short(file, top)}"
    write_json(common / "shipit" / "wave-result.json", out)  # for the app (home/repos.py)
    again = start_command(top, "shipit")
    talk = start_command(top, "home").split(" && ", 1)[1]  # it works in each folder
    (common / "shipit" / "wave-result.txt").write_text(render(out, again, reports, talk=talk) + "\n")
    if Path.cwd() == top:
        again = again.split(" && ", 1)[1]  # the owner is already in the folder
    print(render(out, again, reports, terminal.width(), terminal.color(), talk))


def main():
    try:
        pr, new = settings.parse(" ".join(sys.argv[1:]).split())
        if set(new) == {"provider"} and not pr:  # it is a setting of this Mac, so it needs no repo
            print(terminal.fit(settings.provider(new["provider"])))
            return 0
        top = Path(run("git", "rev-parse", "--show-toplevel"))
        common = common_dir(top)
        settings.write(common, new)
        if new or settings.read(common) != settings.DEFAULT or providers.choice() != providers.AUTO:
            print(terminal.fit(settings.line(common)), flush=True)
        if new and not pr:
            print("Only the setting changed. Nothing starts. To build: shipit")
            return 0
        if pr or one_item(top, common):
            os.execv(sys.executable, [sys.executable, str(HERE / "build.py"), *([pr] if pr else [])])
        wave(top, common)
    except Stop as e:
        print(terminal.fit(str(e)))
        return 1
    except KeyboardInterrupt:
        print("shipit stopped.")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
