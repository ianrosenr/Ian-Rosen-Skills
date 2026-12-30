"""The text that a question session of shipit home gets below the system prompt, so it has it also after Compact."""

from pathlib import Path

import providers
from contracts import ROOT
from roles import NO_PLUGIN, skill_text

ORDERED = ("architecture", "ready")  # the skills that do not have the order of the app. A grill session has its own


def item_rules():
    """The order of the app for the session of an item whose build asked a question (mode planner-hand)."""
    return Path(__file__).with_name("item_rules.md").read_text().split("\n---\n", 1)[1].replace("{skills}", str(ROOT / "skills"))


def loads_skills(provider):
    """True when the program of the provider has the skills: it starts one with its own command."""
    return getattr(providers.adapter(provider), "LOADS_SKILLS", False)


def first_message(provider, role, words):
    """The message that starts the session of a skill, as in roles.start_typed()."""
    start = providers.adapter(provider).SKILL_PROMPT.format(role=role) if loads_skills(provider) else f"Start {role}."
    return f"{start} {words}"


def session_rules(role, compacted, provider):
    """"" when there is nothing to add. compacted: the conversation does not have the message that loaded the skill, so its text comes too.
    A program that does not load skills gets the text of the skill each time."""
    text = ""
    if role in ORDERED:
        order = Path(__file__).with_name("session_rules.md").read_text().split("\n---\n", 1)[1]
        text += order.replace("{role}", role).replace("{skills}", str(ROOT / "skills"))
    again = "Go on where the summary of the conversation says. Do not start again."
    if not loads_skills(provider):
        text += f"\n# The skill of this session\n{skill_text(role)}{NO_PLUGIN}{again if compacted else ''}\n"
    elif compacted:
        folder = ROOT / "skills" / role
        skill = (folder / "SKILL.md").read_text().split("\n---\n", 1)[1].strip()
        text += f"\n# The skill of this session\nThis chat runs /irs:{role}. The folder of the skill is {folder}. {again}\n\n{skill}\n"
    return text
