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


AUTO = "auto"  # shipit chooses the provider at the start of each session, from the usage of each plan
THRESHOLD = 90  # percent of a usage limit. From there on, the next provider runs the new sessions


def choice():
    """What the owner chose: the name of a provider, or `auto`. IRS_PROVIDER counts for one run, then the choice of the owner. No choice: `auto`."""
    chosen = os.environ.get("IRS_PROVIDER") or (CHOICE.read_text().strip() if CHOICE.is_file() else "") or AUTO
    return chosen if chosen == AUTO else check(chosen)


def pick(level, tried=()):
    """(the provider of a new session with a model of this level, why it is not the first one of rules/providers.json). tried: the providers that reached their usage limit in this step.
    The provider is None when each one that can run was tried. `auto`: the first provider that is installed, signed in and below THRESHOLD of the limits that count for its model.
    Each one is above it -> the one with the lowest use. A use that is not known counts as below. No provider is ready -> the first one, and its start says what is wrong."""
    if (chosen := choice()) != AUTO:
        return (None if chosen in tried else chosen), ""
    import usage_limits  # it imports this file

    left = [p for p in PROVIDERS if p not in tried]
    ready = [p for p in left if usage_limits.about(p)["ready"]]
    if not ready:
        return (None if tried else left[0]), ""
    use = {p: usage_limits.percent(p, model(level, p)) or 0 for p in ready}
    got = next((p for p in ready if use[p] < THRESHOLD), None) or min(ready, key=use.get)
    why = [f"{name(p)} reached its usage limit" if p in tried or use.get(p) == 100 else f"{name(p)} is at {use[p]:g} % of its usage limit" if p in ready else f"{name(p)} is not installed or not signed in"
           for p in list(PROVIDERS)[: list(PROVIDERS).index(got)]]
    return got, ", and ".join(why)


def current():
    """The provider of a new session now. With `auto`, the usage decides (pick)."""
    return pick("standard")[0]


def check(name):
    if name not in PROVIDERS:
        raise ValueError(f"shipit does not know the provider `{name}`. It knows: {', '.join(PROVIDERS)}")
    return name


def choose(name):
    """Keep the choice of the owner: the name of a provider, or `auto`."""
    if name != AUTO:
        check(name)
    CHOICE.parent.mkdir(parents=True, exist_ok=True)
    CHOICE.write_text(name + "\n")


def model(level, provider=None):
    """The model of a level (strong, standard) at a provider."""
    return PROVIDERS[provider or pick(level)[0]]["models"][level]


def resolve(mode, provider=None, tried=()):
    """(the provider, its model, why it is not the first provider) for a session of a mode. This is the one place that decides it: pick() gives the provider, and the level of the contract gives the model.
    provider: the one that started the session, for one more prompt to it. tried: see pick(). The provider is None when no provider is left."""
    from contracts import MODES  # contracts.py imports this file

    level = MODES[mode]["level"]
    provider, why = (check(provider), "") if provider else pick(level, tried)
    return provider, provider and model(level, provider), why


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
