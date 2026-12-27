"""The settings of shipit for one clone. Each one is a small file in the git folder, so it is never committed."""

from shell import stop

# setting -> (its file, True when the file means `on`)
SWITCHES = {"approve-plans": ("irs-approve-plans", True), "auto-merge": ("irs-owner-merges", False), "learn": ("irs-learn", True)}
TIERS = {"edge-cases": "irs-edge-cases", "flow": "irs-flow"}  # how many questions the planning sessions ask: ../implementme/tiers.md
TIER_WORDS = ("all", "key", "core")
USAGE = "usage: shipit [PR number] [approve-plans on|off] [auto-merge on|off] [learn on|off] [edge-cases all|key|core] [flow all|key|core]"


def parse(words):
    """(PR number or None, {setting: new value}) of the words that the owner typed."""
    pr, new, left = None, {}, list(words)
    while left:
        word = left.pop(0)
        allowed = ("on", "off") if word in SWITCHES else TIER_WORDS if word in TIERS else ()
        if allowed and left and left[0] in allowed:
            new[word] = left.pop(0)
        elif not allowed and not pr and word.lstrip("#").isdigit():
            pr = word.lstrip("#")
        else:
            stop(f"shipit does not know `{' '.join([word, *left])}`.\n{USAGE}")
    return pr, new


def write(common, new):
    for name, value in new.items():
        if name in TIERS:
            (common / TIERS[name]).write_text(value + "\n")
            continue
        file, means_on = SWITCHES[name]
        if (value == "on") == means_on:
            (common / file).touch()
        else:
            (common / file).unlink(missing_ok=True)
        if name == "approve-plans" and value == "off" and (common / "irs-review").is_file():  # the old name of the file
            (common / "irs-review").unlink()


DEFAULT = {"approve-plans": "off", "auto-merge": "on", "learn": "off", "edge-cases": "key", "flow": "key"}


def read(common):
    """{setting: its value now}."""
    out = {name: "on" if (common / file).exists() == means_on else "off" for name, (file, means_on) in SWITCHES.items()}
    if (common / "irs-review").is_file():
        out["approve-plans"] = "on"
    for name, file in TIERS.items():
        tier = (common / file).read_text().strip() if (common / file).is_file() else ""
        out[name] = tier if tier in TIER_WORDS else "key"
    return out


def line(common):
    return "settings: " + ", ".join(f"{name} {value}" for name, value in read(common).items())
