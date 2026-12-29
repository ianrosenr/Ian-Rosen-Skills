"""Which provider runs the agents, and which model each level is there. rules/providers.json has the table."""

import json
import os
from pathlib import Path

TABLE = json.loads((Path(__file__).resolve().parents[2] / "rules" / "providers.json").read_text())
PROVIDERS = TABLE["providers"]
CHOICE = Path.home() / ".config" / "shipit" / "provider"  # one choice for this Mac: the terminal and shipit home read the same file


def current():
    """The provider of a new session. IRS_PROVIDER counts for one run, then the choice of the owner, then the default."""
    chosen = os.environ.get("IRS_PROVIDER") or (CHOICE.read_text().strip() if CHOICE.is_file() else "") or TABLE["default"]
    return check(chosen)


def check(name):
    if name not in PROVIDERS:
        raise ValueError(f"shipit does not know the provider `{name}`. It knows: {', '.join(PROVIDERS)}")
    return name


def choose(name):
    check(name)
    CHOICE.parent.mkdir(parents=True, exist_ok=True)
    CHOICE.write_text(name + "\n")


def model(level, provider=None):
    """The model of a level (strong, standard) at a provider."""
    return PROVIDERS[provider or current()]["models"][level]
