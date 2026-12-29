"""Each test starts with the environment of a terminal. An agent of shipit has a role and a push block, and the tests that it runs get both.

Each test also starts with no choice of a provider: the choice of the owner of this Mac must not change a test, and no test must change that choice.
"""
import os
import sys
from pathlib import Path

import pytest

for name in [x for x in os.environ if x.startswith(("IRS_", "GIT_CONFIG_"))]:
    del os.environ[name]

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "skills" / "shipit"))
import providers  # noqa: E402


@pytest.fixture(autouse=True)
def no_choice_of_a_provider(monkeypatch, tmp_path_factory):
    monkeypatch.setattr(providers, "CHOICE", tmp_path_factory.mktemp("config") / "shipit" / "provider")
