"""Which provider runs the agents, and which model each level is there. rules/providers.json has the table.

Each provider has one adapter file, provider_<name>.py. Only that file knows the program of the provider.
"""

import importlib
import json
import os
import shutil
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


def name(provider=None):
    """The name of a provider for the owner."""
    return PROVIDERS[provider or current()]["name"]


def missing(provider=None):
    """The reason why a provider cannot run on this Mac, or ""."""
    provider = provider or current()
    program = PROVIDERS[provider]["program"]
    return "" if shutil.which(program) else f"The program `{program}` of {name(provider)} is not installed on this Mac, or it is not on the PATH."


def adapter(provider=None):
    """The file that knows how to start a provider."""
    return importlib.import_module(f"provider_{check(provider or current())}")


def marks():
    """A text that the command of each headless session has, for each provider. run_lock.py finds a session that outlived its run with it."""
    return [adapter(n).MARK for n in PROVIDERS]


def of_session(record):
    """The provider that started a session. A record from before the choice has no provider: only the default was there."""
    return (record or {}).get("provider") or TABLE["default"]


def usd(provider, model, tokens):
    """The cost of tokens ({input, cached, output}) from the price table of the provider. None: the table has no price for this model."""
    price = PROVIDERS[provider].get("usd_per_million", {}).get(model)
    if not price:
        return None
    return sum(tokens.get(kind, 0) * price[kind] for kind in ("input", "cached", "output")) / 1_000_000
