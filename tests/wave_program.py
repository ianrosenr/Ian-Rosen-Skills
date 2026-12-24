"""Runs one wave of skills/shipit/wave.py in its own process, for the free tests. It is not a test file."""
import sys
from pathlib import Path

SHIPIT = Path(__file__).resolve().parents[1] / "skills" / "shipit"


def wave_program(build, more=""):
    """The command of a wave that prints its summary as JSON. build: the command that plays build.py. more: settings, for example `wave.POLL = 1`."""
    code = (f"import json, sys; sys.path.insert(0, {str(SHIPIT)!r}); import ctrl_c, sessions, shell, wave; wave.BUILD = {[str(x) for x in build]!r}\n{more}\n"
            "try:\n    out = wave.run_wave(started=lambda stop_file: ctrl_c.catch(stop_file.touch))\n"
            "except wave.Stop as e:\n    print(json.dumps({'stop': str(e)})); sys.exit(1)\nprint(json.dumps(out))\n")
    return [sys.executable, "-c", code]
