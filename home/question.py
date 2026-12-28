"""Finds out if a message of an agent ends with a question for the owner."""

import re

NOT_ITS_WORDS = re.compile(r"^ *(```|~~~).*?(?:^ *\1|\Z)|^ *[|>].*?$|`[^`\n]*`", re.M | re.S)  # code, tables and quoted lines
QUESTION = re.compile(r"\?(?=\s)|\?[*_)]*(?=\n|$)")  # not `"Which color?"` and not `**Is it safe?** Yes`: the agent reports or answers these itself


def asks_owner(text):
    """True when the last paragraph has a question. The rules of the chats say that a question goes there, and only when it needs an answer."""
    return bool(QUESTION.search(re.split(r"\n\s*\n", NOT_ITS_WORDS.sub("", text).strip())[-1]))
