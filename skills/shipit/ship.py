"""Starts shipit in the terminal of the owner. A script does each step: no Claude session runs it, only the agents of the steps are sessions.

    python3 roles.py shipit [PR number] [setting value ...]     installs the newest skills, then runs this file
    python3 ship.py ...                                         runs the skills of this folder as they are

A PR number -> the agents answer the review comments of that PR (build.py).
An IMPLEMENTME.md in this folder, or a build here that stopped before its end -> that item is built (build.py).
Else a wave builds each item of plan.md that can start (wave.py).
A setting stays for this clone (settings.py). Settings and no PR number -> it changes only the settings and builds nothing.

Ctrl+C one time: no new session starts, and the sessions that run come to their end. Two times: they stop now. The next start continues.
"""

import os
import re
import shlex
import shutil
import subprocess
import sys
import time
from contextlib import suppress
from pathlib import Path

import chunk_report
import ctrl_c
import owner_guides
import settings
from roles import start_command
from run_record import can_continue
from shell import Stop, common_dir, run
from wave import run_wave
from wave_report import render

HERE = Path(__file__).resolve().parent


def show(text):
    text = text.split(" | you review it: ")[0] + (" | you review it" if " | you review it: " in text else "")  # the reasons are in the end text and in wave.log
    with suppress(OSError):  # the owner closed the window: the run must still end well
        print(f"{time.strftime('%H:%M:%S')} {text}", flush=True)


def one_item(top, common):
    """True when this folder has the plan of one item, or a build that did not come to its end."""
    m = re.match(r"t-(\d+)-", run("git", "branch", "--show-current", cwd=top))
    return (top / "IMPLEMENTME.md").exists() or bool(m and can_continue(common / "shipit" / f"T-{m.group(1)}"))


def wave(top, common):
    def started(stop_file):
        def first():
            stop_file.touch()
            print("\nshipit starts no new session. It ends when the sessions that run are done. Press Ctrl+C again to stop them now.", flush=True)

        ctrl_c.catch(first)
        print("shipit builds each item that can start. It ends when only you can move the work.\n"
              f"- See the progress from another terminal: tail -f {shlex.quote(str(stop_file.with_name('wave.log')))}\n"
              "- Stop: press Ctrl+C.\n", flush=True)
        r = subprocess.run([sys.executable, str(HERE / "ahead.py"), "--open"], cwd=top, capture_output=True, text=True)
        print(f"{(r.stdout + r.stderr).strip()}\n", flush=True)

    out = run_wave(show, started)
    reports = []
    for n in out["chunk_reports_needed"]:
        try:
            reports.append(chunk_report.write(top, out["repo"], n))
        except Exception as e:  # a report is for the daily review. It must not hide the result of the run
            reports.append(f"chunk {n}: not written: {type(e).__name__}: {e}")
    owner_guides.add(top, common, out, show)
    again = start_command(top, "shipit")
    (common / "shipit" / "wave-result.txt").write_text(render(out, again, reports) + "\n")
    width = max(40, min(100, shutil.get_terminal_size().columns))
    print(render(out, again, reports, width, color=sys.stdout.isatty() and "NO_COLOR" not in os.environ))


def main():
    try:
        pr, new = settings.parse(" ".join(sys.argv[1:]).split())
        top = Path(run("git", "rev-parse", "--show-toplevel"))
        common = common_dir(top)
        settings.write(common, new)
        print(settings.line(common), flush=True)
        if new and not pr:
            print("Only the setting changed. Nothing starts. To build: shipit")
            return 0
        if pr or one_item(top, common):
            os.execv(sys.executable, [sys.executable, str(HERE / "build.py"), *([pr] if pr else [])])
        wave(top, common)
    except Stop as e:
        print(e)
        return 1
    except KeyboardInterrupt:
        print("shipit stopped.")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
