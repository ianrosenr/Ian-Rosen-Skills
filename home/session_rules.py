"""The text that a question session of shipit home gets below the system prompt, so it has it also after Compact."""

from pathlib import Path

import providers
from contracts import ROOT
from roles import NO_PLUGIN, skill_text

ORDERED = ("architecture",)  # the skills that get the order of the app. Grill has its own order, and ready keeps its standard rules


def loads_skills(provider):
    """True when the program of the provider has the skills: it starts one with its own command."""
    return getattr(providers.adapter(provider), "LOADS_SKILLS", False)


def first_message(provider, role, words):
    """The message that starts the session of a skill, as in roles.start_typed()."""
    start = providers.adapter(provider).SKILL_PROMPT.format(role=role) if loads_skills(provider) else f"Start {role}."
    return f"{start} {words}"


def to_lead():
    """The part of session_rules.md that each separate chat needs."""
    text = Path(__file__).with_name("session_rules.md").read_text()
    return text[text.index("## A message to the lead agent"):]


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
