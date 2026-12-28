"""Free tests for skills/research/ask.py, with a fake `claude`. Run: uv run --with pytest pytest tests/test_ask_research.py"""
import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

ASK = Path(__file__).resolve().parents[1] / "skills" / "research" / "ask.py"
CLAUDE = r'''#!/usr/bin/env python3
import json, os, re, sys
from pathlib import Path
prompt = sys.stdin.read()
Path(os.environ["CALL"]).write_text(json.dumps({"args": sys.argv[1:], "prompt": prompt, "role": os.environ["IRS_ROLE"]}))
if os.environ["END"] == "file":
    Path(re.search(r"(?m)^File: (\S+)$", prompt)[1]).write_text("findings\n")
print(json.dumps({"result": "the short answer " * 40, "total_cost_usd": 1}))
'''


@pytest.fixture
def ask(tmp_path):
    subprocess.run(["git", "init", "-q", "-b", "main", "app"], cwd=tmp_path, check=True)
    (tmp_path / "bin").mkdir()
    for name, text in (("claude", CLAUDE), ("caffeinate", "#!/bin/sh\n")):
        (tmp_path / "bin" / name).write_text(text)
        (tmp_path / "bin" / name).chmod(0o755)

    def start(file="docs/research/2026-01-01-queue.md", end="file"):
        env = {**os.environ, "PATH": f"{tmp_path / 'bin'}:{os.environ['PATH']}", "HOME": str(tmp_path), "CALL": str(tmp_path / "call"), "END": end}
        r = subprocess.run([sys.executable, str(ASK), "--by", "grill", "--file", file], cwd=tmp_path / "app", env=env, input="Question: which queue?\n", capture_output=True, text=True)
        return r, json.loads((tmp_path / "call").read_text()) if (tmp_path / "call").exists() else None
    return start


def test_the_talk_gets_the_whole_answer_and_the_agent_has_the_web_tools(ask):
    r, call = ask()
    assert r.returncode == 0 and r.stdout.count("the short answer") == 40, r.stderr
    assert call["role"] == "research-agent" and call["prompt"].startswith("Question: which queue?\nCalled by: /irs:grill\nFile: /")
    assert "WebSearch" in call["args"][call["args"].index("--tools") + 1]
    assert "exists" in ask()[0].stderr  # a second question never replaces the findings


def test_no_findings_file_is_an_error(ask):
    r, _ = ask(end="nothing")
    assert r.returncode and "no findings file" in r.stderr or "did not end well" in r.stderr


def test_the_findings_go_only_to_the_research_folder(ask):
    r, call = ask("plan.md")
    assert r.returncode and "docs/research/" in r.stderr and call is None
