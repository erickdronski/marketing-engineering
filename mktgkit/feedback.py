"""Check whether a revision request names an actionable, locatable change."""

import re

from .errors import MktgError

VAGUE = re.compile(
    r"\b(?:make it better|not quite right|more punchy|try again|improve it|needs work)\b", re.IGNORECASE
)
VERBS = (
    "cut",
    "lead",
    "add",
    "remove",
    "replace",
    "move",
    "shorten",
    "cite",
    "name",
    "quote",
    "split",
    "explain",
    "clarify",
    "show",
    "delete",
    "rewrite",
)
PLACES = (
    "headline",
    "first line",
    "opening",
    "call to action",
    "subject line",
    "paragraph",
    "sentence",
    "caption",
    "hero",
    "meta description",
    "alt text",
)


def _inflected(verb):
    # Reviewers write "shortened", "cutting" and "replaced" as often as the imperative.
    if verb.endswith("e"):
        return verb[:-1] + r"(?:e|es|ed|ing)"
    # Only the verb's own last letter may double (cut → cutting), so "address" is not "add".
    return verb + r"(?:s|es|ed|ing|" + re.escape(verb[-1]) + r"(?:ed|ing))?"


CONCRETE = re.compile(
    r"\b(?:"
    + "|".join(_inflected(v) for v in VERBS)
    + r"|"
    + "|".join(re.escape(p) for p in PLACES)
    + r")s?\b",
    re.IGNORECASE,
)


def validate(text):
    if len(re.findall(r"\b[\w'-]+\b", text)) < 5 or not CONCRETE.search(VAGUE.sub("", text)):
        raise MktgError(
            "feedback needs a specific edit", fix="Name what to change or where, in at least five words."
        )
