"""The text that a question session of shipit home gets below the system prompt, so it has it also after Compact."""

from pathlib import Path

from contracts import ROOT

ORDERED = ("architecture", "ready")  # the skills that do not have the order of the app. A grill session has its own


def item_rules():
    """The order of the app for the session of an item whose build asked a question (mode planner-hand)."""
    return Path(__file__).with_name("item_rules.md").read_text().split("\n---\n", 1)[1].replace("{skills}", str(ROOT / "skills"))


def session_rules(role, compacted):
    """"" when there is nothing to add. compacted: the conversation does not have the message that loaded the skill, so its text comes too."""
    text = ""
    if role in ORDERED:
        order = Path(__file__).with_name("session_rules.md").read_text().split("\n---\n", 1)[1]
        text += order.replace("{role}", role).replace("{skills}", str(ROOT / "skills"))
    if compacted:
        folder = ROOT / "skills" / role
        skill = (folder / "SKILL.md").read_text().split("\n---\n", 1)[1].strip()
        text += f"\n# The skill of this session\nThis chat runs /irs:{role}. The folder of the skill is {folder}. Go on where the summary of the conversation says. Do not start again.\n\n{skill}\n"
    return text
