"""agent_identity_v2 — WS-R1.4, D6.

The human-name guard is the point (v1's docstring, copied here because it
must survive verbatim through v2): a person named Claude, Devin, Goose, or
Gemini must never classify as software; the same names WITH a bot marker
or vendor domain must. Below are the exact v1 guard cases from
tests/test_agent_identity.py, re-run through classify_commit in BOTH
positions a v2 caller can put an identity: as the commit's author, and as
a Co-authored-by trailer — the guard has to hold in both places, not just
the one v1 already covered.
"""
from __future__ import annotations

import subprocess

from fixture_repo import build_fixture_repo

from campanile.agent_identity import classify
from campanile.agent_identity_v2 import EPOCH, classify_commit, parse_coauthor

PLAIN_HUMAN = ("Alice Human", "alice@example.com")  # never classifies, either position


def test_epoch_constant():
    assert EPOCH == "identity_v2_trailer"


# ---------------------------------------------------------------------------
# The human-name guard, copied from tests/test_agent_identity.py, run
# through classify_commit's AUTHOR position.
# ---------------------------------------------------------------------------

def test_guarded_names_as_author_stay_human_without_markers():
    for name in ("Claude Monet", "Devin Smith", "Goose Gossage", "Gemini Blake"):
        result = classify_commit(name, None, [])
        assert result["author_class"] is None
        assert result["delegated"] is False
        assert result["strongest_class"] is None


def test_guarded_names_as_author_classify_with_marker_or_domain():
    cases = [
        ("claude[bot]", None),
        ("Claude", "noreply@anthropic.com"),
        ("devin-ai-integration[bot]", None),
        ("Goose Agent", None),
    ]
    for name, email in cases:
        result = classify_commit(name, email, [])
        assert result["author_class"] == "generative"
        assert result["delegated"] is True
        assert result["strongest_class"] == "generative"


# ---------------------------------------------------------------------------
# The same guard, run through classify_commit's CO-AUTHOR position — the
# position v2 actually adds. The author is plain-human throughout, so any
# "delegated" flip below can only be coming from the co-author reading.
# ---------------------------------------------------------------------------

def test_guarded_names_as_coauthor_stay_human_without_markers():
    for name in ("Claude Monet", "Devin Smith", "Goose Gossage", "Gemini Blake"):
        result = classify_commit(*PLAIN_HUMAN, [(name, None)])
        assert result["author_class"] is None
        assert result["delegated"] is False
        assert result["strongest_class"] is None


def test_guarded_names_as_coauthor_classify_with_marker_or_domain():
    cases = [
        ("claude[bot]", None),
        ("Claude", "noreply@anthropic.com"),
        ("devin-ai-integration[bot]", None),
        ("Goose Agent", None),
    ]
    for name, email in cases:
        result = classify_commit(*PLAIN_HUMAN, [(name, email)])
        assert result["author_class"] is None  # the AUTHOR is still plain human
        assert result["delegated"] is True      # the co-author alone flips it
        assert result["strongest_class"] == "generative"


# ---------------------------------------------------------------------------
# The two cases named explicitly in WS-R1.4 item 4.
# ---------------------------------------------------------------------------

def test_claude_smith_personal_email_coauthor_does_not_flip_delegated():
    result = classify_commit(*PLAIN_HUMAN,
                             [("Claude Smith", "claude.smith@gmail.com")])
    assert result["author_class"] is None
    assert result["delegated"] is False
    assert result["strongest_class"] is None


def test_claude_anthropic_email_coauthor_flips_delegated():
    result = classify_commit(*PLAIN_HUMAN, [("Claude", "noreply@anthropic.com")])
    assert result["delegated"] is True
    assert result["strongest_class"] == "generative"


# ---------------------------------------------------------------------------
# parse_coauthor: angle-bracket edge cases (item 3).
# ---------------------------------------------------------------------------

def test_parse_coauthor_name_and_email():
    assert parse_coauthor("Claude <noreply@anthropic.com>") == (
        "Claude", "noreply@anthropic.com")


def test_parse_coauthor_missing_email():
    assert parse_coauthor("Just A Name") == ("Just A Name", None)


def test_parse_coauthor_strips_surrounding_whitespace():
    assert parse_coauthor("  Bob Jones <bob@example.com>  ") == (
        "Bob Jones", "bob@example.com")


def test_parse_coauthor_empty_angle_brackets():
    assert parse_coauthor("Name <>") == ("Name", None)


def test_parse_coauthor_unclosed_bracket_falls_back_to_whole_string_as_name():
    assert parse_coauthor("Broken <not-closed") == ("Broken <not-closed", None)


def test_parse_coauthor_name_with_internal_whitespace_before_bracket():
    assert parse_coauthor("Carol Multi Word   <carol@example.com>") == (
        "Carol Multi Word", "carol@example.com")


# ---------------------------------------------------------------------------
# Fixture integration (item 4): the D16 fixture's delegated-trailer commit
# is delegated=True under v2 while its author_class is None ("neither" in
# the fixture's own vocabulary) under v1 -- the gap this module exists to
# close. Every OTHER commit's delegated flag is checked against the
# formula in classify_commit's own docstring: delegated iff author OR any
# co-author is generative under v1 -- read literally, that is also true of
# every BOT-authored fixture commit (v1 already sees those; there is no
# gap there, v2 just agrees). See the STOP-AND-ASK log for why this test
# does not assert "every other commit is delegated=False" verbatim.
# ---------------------------------------------------------------------------

SEP1, SEP2 = "\x01", "\x02"


def _load_commit_identities(root):
    """First-parent order: {"author_name", "author_email", "co_authors"}
    per commit, read straight from git -- replay.py's Commit never carries
    email or trailers (v1 stays author-string-only, by design), so this is
    independent, test-only glue, not a v1/v2 code path."""
    fmt = f"%an{SEP1}%ae{SEP1}%(trailers:key=Co-authored-by,valueonly,separator={SEP2})"
    out = subprocess.run(
        ["git", "-C", str(root), "log", "--first-parent", "--reverse",
         f"--format={fmt}", "HEAD"],
        check=True, capture_output=True, text=True,
    ).stdout
    records = []
    for line in out.rstrip("\n").split("\n"):
        an, ae, trailer_blob = line.split(SEP1)
        co_authors = [parse_coauthor(t) for t in trailer_blob.split(SEP2) if t.strip()]
        records.append({"author_name": an, "author_email": ae, "co_authors": co_authors})
    return records


def test_fixture_delegated_trailer_commit_is_the_gap(tmp_path):
    exp = build_fixture_repo(tmp_path)
    records = _load_commit_identities(tmp_path)
    assert len(records) == exp["n_commits_first_parent"] == 20

    trailer_idx = exp["delegated_trailer_commit_index"]
    r = records[trailer_idx]
    assert r["co_authors"] == [("Claude", "noreply@anthropic.com")]

    result = classify_commit(r["author_name"], r["author_email"], r["co_authors"])

    # v1: this commit's AUTHOR (bob) is "neither" -- None, exactly what
    # the fixture's own authors_v1_class records for bob.
    assert exp["delegated_trailer_v1_class"] == "neither"
    assert exp["authors_v1_class"]["bob"] == "neither"
    assert result["author_class"] is None

    # v2: the trailer alone is enough -- delegated, with no author-side
    # signal at all. This is the gap D6 exists to close.
    assert result["delegated"] is True
    assert result["strongest_class"] == "generative"


def test_fixture_every_commits_delegated_flag_matches_the_formula(tmp_path):
    exp = build_fixture_repo(tmp_path)
    records = _load_commit_identities(tmp_path)
    trailer_idx = exp["delegated_trailer_commit_index"]

    results = [classify_commit(rec["author_name"], rec["author_email"],
                               rec["co_authors"])
              for rec in records]

    for i, (rec, result) in enumerate(zip(records, results)):
        author_is_generative = classify(rec["author_name"], rec["author_email"]) == "generative"
        has_generative_coauthor = any(
            classify(name, email) == "generative" for name, email in rec["co_authors"]
        )
        expected_delegated = author_is_generative or has_generative_coauthor
        assert result["delegated"] == expected_delegated, (i, rec)

    # Concretely: bot-authored commits (v1 already sees these -- no gap)
    # plus the one trailer commit (the gap) are delegated; every
    # plain-human, no-trailer commit is not. 20 total: 7 bot-authored +
    # 1 trailer commit = 8 delegated, 12 not.
    delegated_indices = {i for i, r in enumerate(results) if r["delegated"]}
    bot_authored_indices = {
        i for i, rec in enumerate(records)
        if classify(rec["author_name"], rec["author_email"]) == "generative"
    }
    assert trailer_idx not in bot_authored_indices  # bob, not bot -- the gap is real
    assert delegated_indices == bot_authored_indices | {trailer_idx}
    assert len(delegated_indices) == 8
    assert len(records) - len(delegated_indices) == 12
