#!/usr/bin/env python3
"""
Shared helpers for every ingester: marker escaping and whitespace cleanup.

fpdf2 markdown markers have no escape syntax, so a literal "**", "__", "--",
"~~", or a "](" in body text would be parsed as formatting. esc() inserts a
zero-width space between the two marker chars so the 2-char match never
triggers; the text reads identically. Every ingester must esc() raw source text
BEFORE adding its own markers.
"""

ZWSP = "​"
_MARKERS = ("**", "__", "--", "~~")


def esc(s):
    if not s:
        return s
    for mk in _MARKERS:
        s = s.replace(mk, mk[0] + ZWSP + mk[1])
    return s.replace("](", "]" + ZWSP + "(")


def clean(s):
    """Collapse internal whitespace/newlines to single spaces, strip ends."""
    return " ".join(s.split())
