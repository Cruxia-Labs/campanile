"""agent_identity_v2 — commit-level delegation reading (D6).

`campanile.agent_identity` (v1, FROZEN — sealed studies cite it) answers
one question from an author identity string alone: does this AUTHOR
present as software? v1 never reads a commit's message body, so a human
author who used an AI agent and disclosed it via a `Co-authored-by:`
trailer is invisible to v1 — the custody arithmetic (`replay.py`) stays
author-only and stays that way (frozen, by design: it is what the sealed
studies measured).

This module adds a SECOND reading, at COMMIT granularity rather than line
granularity: given one commit's author identity plus its parsed
`Co-authored-by` trailers, is this commit DELEGATED — did an AI-presenting
identity, author or co-author, touch it? `classify_commit` never
re-implements v1's classification rules; it imports and calls the frozen
`classify()` for every identity it looks at (author, then each co-author),
so the human-name guard (a person named Claude/Devin/Goose/Gemini is never
software without a bot marker or vendor domain) applies identically here.

THE DUAL-SERIES LAW (D6): v1 stays the line-custody attribution — every
number `replay.py`/`custody.py` produce is unchanged and carries the
`identity_v1_author` epoch (v1 has no such module constant; that name is
this docstring's label for it, not code). v2, this module, yields a
DIFFERENT, commit-level series — "delegated-commit share", "lines born in
delegated commits" — carrying the `EPOCH` constant below,
`identity_v2_trailer`. THE TWO SERIES NEVER MERGE: a v1 custody count and a
v2 delegated-commit count are never added, averaged, or substituted for
one another in any render: they answer different questions (who does the
git record say wrote this surviving line vs. was AI disclosed as present
on this commit), and every rendered number must carry which of the two
questions it is answering.

As with v1: classification here is a reading of the record of delegation,
never an identity claim. Author and co-author strings are repo-recorded,
self-reported, and spoofable by anyone with push access.
"""
from __future__ import annotations

import re

from campanile.agent_identity import classify

EPOCH = "identity_v2_trailer"

_COAUTHOR_RE = re.compile(r"^(?P<name>.*?)\s*<(?P<email>[^<>]*)>\s*$")


def parse_coauthor(trailer_value):
    """Parse one `Co-authored-by` trailer VALUE (the text after the key —
    e.g. "Claude <noreply@anthropic.com>", not the "Co-authored-by:"
    prefix) into (name, email). Tolerates a missing or empty email: returns
    (value.strip(), None)."""
    value = trailer_value.strip()
    m = _COAUTHOR_RE.match(value)
    if m:
        email = m.group("email").strip()
        return m.group("name").strip(), (email or None)
    return value, None


def classify_commit(author_name, author_email, co_authors):
    """One commit's delegation reading.

    co_authors: list of (name, email_or_None) tuples — already parsed
    (see parse_coauthor) `Co-authored-by` values.

    Returns {"author_class": ..., "delegated": bool, "strongest_class":
    ...}. author_class is v1's classify(author_name, author_email) verbatim
    ("generative", "mechanical", or None) — the SAME predicate, called
    (never copied). delegated is True iff the author OR any co-author
    classifies "generative" under that same predicate: a bot-authored
    commit is delegated with no trailer needed, and a human-authored
    commit with a generative co-author trailer is delegated too — that
    second case, undetectable from author identity alone, is the v1/v2
    gap this module exists to close. strongest_class is "generative" if
    any identity (author or co-author) is generative, else "mechanical" if
    any is mechanical, else the author's own class (None stays None — an
    all-neither commit has no stronger class to fall back to)."""
    author_class = classify(author_name, author_email)
    co_classes = [classify(name, email) for name, email in co_authors]

    delegated = author_class == "generative" or "generative" in co_classes

    if delegated:
        strongest_class = "generative"
    elif author_class == "mechanical" or "mechanical" in co_classes:
        strongest_class = "mechanical"
    else:
        strongest_class = author_class  # None stays None

    return {
        "author_class": author_class,
        "delegated": delegated,
        "strongest_class": strongest_class,
    }
