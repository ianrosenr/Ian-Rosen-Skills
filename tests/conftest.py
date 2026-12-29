"""Each test starts with the environment of a terminal. An agent of shipit has a role and a push block, and the tests that it runs get both.

No test reads the choice of the owner of this Mac, the real usage of a plan, or the real login of a program, and no test changes them:
- A program that a test starts gets IRS_PROVIDER with the default provider. A test of another choice sets its own value, or removes it and gives its own usage file.
- In the test process, the choice file and the usage file are temporary, and each provider counts as ready with a usage that is not known.
- shipit home reads the usage in the thread of the test, not in its own thread.
"""
import os
import sys
from pathlib import Path

import pytest

for name in [x for x in os.environ if x.startswith(("IRS_", "GIT_CONFIG_"))]:
    del os.environ[name]

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "skills" / "shipit"))
import providers  # noqa: E402
import usage_limits  # noqa: E402

os.environ["IRS_PROVIDER"] = providers.TABLE["default"]


@pytest.fixture(autouse=True)
def no_choice_and_no_usage_of_the_owner(monkeypatch, tmp_path_factory):
    folder = tmp_path_factory.mktemp("config") / "shipit"
    monkeypatch.setattr(providers, "CHOICE", folder / "provider")
    monkeypatch.setattr(usage_limits, "FILE", folder / "usage.json")
    monkeypatch.setattr(usage_limits, "ask", lambda provider: (True, None))
    if "chosen" in sys.modules:  # shipit home reads the usage in a thread. A thread that outlives its test would read the real files of the owner, so a test reads at once
        monkeypatch.setattr(sys.modules["chosen"].Chosen, "look", lambda self: self.read())
