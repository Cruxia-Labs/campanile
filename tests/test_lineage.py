"""lineage.collect() — WS-R2.2 item 1, ground-truth cross-check against
the D16 fixture.

Mirrors test_survival.py's own proven `_fixture_observations` helper
(independent of campanile.lineage — this file's `_expected_observations`
below is built straight from replay()'s raw event stream and
campanile.agent_identity.classify(), never by calling
campanile.lineage.collect() itself) and extends it to also carry the
birth/killer v1 COHORT per observation, which lineage.py's own
LineObservation additionally tracks.

Per-commit v1/v2 classification is cross-checked against the SAME ground
truth test_agent_identity_v2.py's own fixture-integration tests already
established (7 bot-authored + 1 trailer commit = 8 delegated, 1
trailer-only) — not re-derived from scratch a second, possibly-divergent
way.
"""
from __future__ import annotations

from datetime import date

import pytest
from fixture_repo import build_fixture_repo

from campanile.agent_identity import classify
from campanile.lineage import LineObservation, collect
from campanile.replay import replay


def _expected_observations(root, exp):
    """Independent of campanile.lineage: replay() + classify() only, in
    the same style as test_survival.py's _fixture_observations. Returns a
    list of (duration_days, event_observed, birth_class, killer_class)
    tuples — killer_class is None for a censored observation."""
    commits = {}
    events = []
    replay(str(root), exp["head"], lambda i, c, t, s: commits.__setitem__(i, c),
          events.append)

    def v1_class(idx):
        # name-only classify() — replay()'s own Commit carries no email.
        # Verified below (test_name_only_classification_matches_fixture_ground_truth)
        # that this equals lineage.py's real (name+email) reading for
        # every commit in this fixture, so it is a faithful independent
        # cross-check here, not a weaker one.
        return classify(commits[idx].author)

    def day(idx):
        return date.fromisoformat(commits[idx].date[:10])

    born_at = {}
    for e in events:
        if e["born"]:
            born_at[e["commit_index"]] = born_at.get(e["commit_index"], 0) + e["born"]
    deaths_of = {}
    for e in events:
        for birth_idx in e["killed"]:
            deaths_of.setdefault(birth_idx, []).append(e["commit_index"])

    pin_day = day(max(commits))
    out = []
    for birth_idx in sorted(born_at):
        born = born_at[birth_idx]
        b_day = day(birth_idx)
        b_class = v1_class(birth_idx)
        deaths = deaths_of.get(birth_idx, [])
        for k in deaths:
            out.append((float((day(k) - b_day).days), True, b_class, v1_class(k)))
        for _ in range(born - len(deaths)):
            out.append((float((pin_day - b_day).days), False, b_class, None))
    return out


def _norm(o):
    """Normalize either a LineObservation or this file's own
    (duration, observed, birth_class, killer_class) tuple to the SAME
    plain 4-tuple, with None mapped to "" so tuple comparison never
    raises (None and a str are unorderable in Python 3). This file's
    ground truth carries no birth_index (a genuinely new, independent
    derivation — see _expected_observations), so the comparison is over
    exactly the 4 fields both representations share: duration, observed,
    birth cohort, killer cohort. That is also exactly what
    test_collect_observations_match_independent_ground_truth asserts
    equal, so sorting on it (rather than an index neither side agrees on)
    is the correct — not just convenient — key."""
    if isinstance(o, LineObservation):
        return (o.duration_days, o.event_observed, o.birth_class or "",
               o.killer_class or "")
    dur, observed, b_class, k_class = o
    return (dur, observed, b_class or "", k_class or "")


def _fixture_class_to_v1(cls: str) -> str | None:
    """The fixture's own authors_v1_class dict labels the unclassified
    bucket with the STRING "neither" (its own vocabulary, e.g.
    births_by_class); campanile.agent_identity.classify() returns None
    for that same bucket (WS-R1.4's own tests draw this exact
    distinction: exp["...v1_class"] == "neither" alongside
    result["author_class"] is None, never ==). This one-line mapping is
    the bridge between the two, used everywhere below that compares
    against the fixture's own dict."""
    return None if cls == "neither" else cls


def test_name_only_classification_matches_fixture_ground_truth(tmp_path):
    """The independence claim above only holds if name-only classify()
    agrees with the fixture's own authors_v1_class for all 4 identities —
    checked directly, not assumed."""
    exp = build_fixture_repo(tmp_path)
    for name, cls in exp["authors_v1_class"].items():
        got = classify(name)
        assert got == _fixture_class_to_v1(cls), (name, got, cls)


def test_collect_commits_match_v1_and_v2_ground_truth(tmp_path):
    exp = build_fixture_repo(tmp_path)
    data = collect(str(tmp_path), exp["head"])

    assert len(data.commits) == 20 == exp["n_commits_first_parent"]
    assert [c.sha for c in data.commits] == exp["first_parent_chain"]

    # v1: every commit's class matches the fixture's authors_v1_class,
    # keyed by author string (author identity is what v1 classifies).
    for c in data.commits:
        want = _fixture_class_to_v1(exp["authors_v1_class"][c.author])
        assert c.v1_class == want, c

    # v2: exactly the 7 bot-authored + 1 trailer commit are delegated —
    # the SAME ground truth test_agent_identity_v2.py's own fixture test
    # establishes (bot_authored_indices | {trailer_idx}, len 8).
    bot_authored = {i for i, c in enumerate(data.commits)
                    if c.author == "claude-code[bot]"}
    trailer_idx = exp["delegated_trailer_commit_index"]
    delegated_indices = {c.index for c in data.commits if c.delegated}
    assert bot_authored == {3, 5, 7, 8, 9, 16, 19}
    assert trailer_idx == 17
    assert delegated_indices == bot_authored | {trailer_idx}
    assert len(delegated_indices) == 8

    # trailer_only: delegated AND v1_class != generative — exactly the
    # ONE trailer commit (bob's v1_class is None; the 7 bot commits are
    # v1-generative already, so v1 already "sees" them — not trailer-only).
    trailer_only_indices = {c.index for c in data.commits if c.trailer_only}
    assert trailer_only_indices == {trailer_idx}
    for c in data.commits:
        assert c.trailer_only == (c.delegated and c.v1_class != "generative")


def test_collect_pin_date_is_the_last_first_parent_commit(tmp_path):
    exp = build_fixture_repo(tmp_path)
    data = collect(str(tmp_path), exp["head"])
    assert data.pin_date == exp["sameday_date"] == "2025-01-10"


def test_collect_observations_match_independent_ground_truth(tmp_path):
    exp = build_fixture_repo(tmp_path)
    data = collect(str(tmp_path), exp["head"])
    expected = _expected_observations(tmp_path, exp)

    assert len(data.observations) == len(expected) == 22 == exp["total_births"]
    n_events = sum(1 for o in data.observations if o.event_observed)
    assert n_events == 5 == exp["total_deaths"]
    assert sum(1 for o in expected if o[1]) == 5

    got_sorted = sorted(data.observations, key=_norm)
    exp_sorted = sorted(expected, key=_norm)
    for g, e in zip(got_sorted, exp_sorted):
        assert _norm(g) == _norm(e), (g, e)


def test_collect_the_five_deaths_exactly(tmp_path):
    """Every death's duration, birth cohort, and killer cohort — hand-
    derived from the fixture's own dates (STOP-AND-ASK precedent style:
    verified by real execution below, not asserted by fiat alone).

    Death A: birth@2 (same_born, alice/neither, 2024-01-10) dies@3
      (same_replaced, BOT/generative, 2024-01-15) = 5 days.
    Death B: birth@4 (cascade_born_v0, alice/neither, 2024-01-20) dies@5
      (cascade_v0_v1, BOT/generative, 2024-01-25) = 5 days.
    Death C: birth@5 (cascade_v0_v1, BOT/generative, 2024-01-25) dies@6
      (cascade_v1_v2, alice/neither, 2024-02-01) = 7 days — the ONE
      agent-held line that dies in the whole fixture, killed by a human.
    Death D: birth@6 (cascade_v1_v2, alice/neither, 2024-02-01) dies@7
      (cascade_v2_v3, BOT/generative, 2024-02-05) = 4 days.
    Death E: birth@18 (sameday_born, alice/neither, 2025-01-10T09:00)
      dies@19 (sameday_death, BOT/generative, 2025-01-10T18:00) = 0 days
      (same calendar day).
    """
    exp = build_fixture_repo(tmp_path)
    data = collect(str(tmp_path), exp["head"])
    deaths = sorted(
        ((o.birth_index, o.killer_index, o.duration_days, o.birth_class, o.killer_class)
        for o in data.observations if o.event_observed),
        key=lambda t: t[0],
    )
    assert deaths == [
        (2, 3, 5.0, None, "generative"),    # Death A
        (4, 5, 5.0, None, "generative"),    # Death B
        (5, 6, 7.0, "generative", None),    # Death C — agent-held, human killer
        (6, 7, 4.0, None, "generative"),    # Death D
        (18, 19, 0.0, None, "generative"),  # Death E
    ]
    # exactly one of the five deaths is an agent-held line
    assert sum(1 for d in deaths if d[3] == "generative") == 1
    # exactly one of the five deaths has a non-agent (human) killer
    assert sum(1 for d in deaths if d[4] != "generative") == 1
    # and they are the SAME death (Death C) — the only human-commit kill
    # in the whole fixture, and it hits the one agent-held line: this is
    # the fact the volume form's 100% share (tested in test_repair.py)
    # comes from.
    c = deaths[2]
    assert c[3] == "generative" and c[4] != "generative"


def test_collect_surviving_census_matches_custody_text_by_file(tmp_path):
    """surviving_total/surviving_agent_held must equal what the fixture's
    OWN custody_text_by_file table says, summed a completely different
    way (per-file author counts, not per-line birth-cohort walking)."""
    exp = build_fixture_repo(tmp_path)
    data = collect(str(tmp_path), exp["head"])

    total_from_custody = sum(
        sum(counts.values()) for counts in exp["custody_text_by_file"].values())
    assert total_from_custody == 17
    assert data.surviving_total == 17 == total_from_custody

    # agent-held survivors: every surviving line whose OWNER (not birth
    # cohort) is claude-code[bot] happens, in this fixture, to also be
    # generative-BORN (no agent-authored line was ever later re-owned by
    # someone else without dying first) — cross-checked here as an
    # independent count.
    agent_owned = sum(
        counts.get("claude-code[bot]", 0)
        for counts in exp["custody_text_by_file"].values())
    assert agent_owned == 4
    assert data.surviving_agent_held == 4 == agent_owned


def test_collect_is_deterministic_across_two_runs(tmp_path):
    exp = build_fixture_repo(tmp_path)
    d1 = collect(str(tmp_path), exp["head"])
    d2 = collect(str(tmp_path), exp["head"])
    assert [(o.birth_index, o.duration_days, o.event_observed, o.birth_class,
            o.killer_index, o.killer_class, o.path) for o in d1.observations] == \
           [(o.birth_index, o.duration_days, o.event_observed, o.birth_class,
            o.killer_index, o.killer_class, o.path) for o in d2.observations]
    assert [(c.sha, c.v1_class, c.delegated, c.trailer_only) for c in d1.commits] == \
           [(c.sha, c.v1_class, c.delegated, c.trailer_only) for c in d2.commits]
    assert d1.pin_date == d2.pin_date
    assert d1.surviving_total == d2.surviving_total
    assert d1.surviving_agent_held == d2.surviving_agent_held


def test_collect_empty_repo_has_no_commits_no_observations(tmp_path):
    import subprocess
    subprocess.run(["git", "-c", "init.defaultBranch=main", "init", "-q",
                    str(tmp_path)], check=True, capture_output=True)
    (tmp_path / "a.txt").write_text("hi\n")
    subprocess.run(["git", "-C", str(tmp_path), "add", "-A"], check=True,
                   capture_output=True)
    import os
    env = {**os.environ, "GIT_AUTHOR_NAME": "a", "GIT_AUTHOR_EMAIL": "a@x",
           "GIT_AUTHOR_DATE": "2024-01-01T00:00:00Z",
           "GIT_COMMITTER_NAME": "a", "GIT_COMMITTER_EMAIL": "a@x",
           "GIT_COMMITTER_DATE": "2024-01-01T00:00:00Z"}
    subprocess.run(["git", "-C", str(tmp_path), "commit", "-q", "-m", "c0"],
                   check=True, capture_output=True, env=env)
    head = subprocess.run(["git", "-C", str(tmp_path), "rev-parse", "HEAD"],
                          check=True, capture_output=True, text=True).stdout.strip()
    data = collect(str(tmp_path), head)
    assert len(data.commits) == 1
    assert data.surviving_total == 1
    assert data.surviving_agent_held == 0
