"""survival math — WS-R1.3, D4/D5.

Kaplan-Meier with right-censoring, the Mantel-Haenszel rate ratio, and the
age-decile bucketing helper. campanile/survival.py is pure stdlib and never
imports campanile.replay (survival.py's own law) — the fixture-integration
test at the bottom is where the two meet: it runs the real replay() event
stream against the D16 fixture, turns it into (duration_days,
event_observed) pairs by hand (test-only glue), and only THEN calls
km_curve on the result.
"""
from __future__ import annotations

from collections import Counter
from datetime import date
from fractions import Fraction

import pytest
from fixture_repo import build_fixture_repo

from campanile.replay import Commit, replay
from campanile.survival import age_deciles, km_curve, mh_rate_ratio


# ---------------------------------------------------------------------------
# km_curve: the mandatory hand-computed example (WS-R1.3 item 2)
# ---------------------------------------------------------------------------

def test_km_curve_mandatory_hand_computed_example():
    observations = [(1, True), (2, True), (3, False), (4, True), (5, False)]
    result = km_curve(observations)

    assert result["times"] == [1, 2, 4]
    assert result["survival"] == pytest.approx([0.8, 0.6, 0.3], abs=1e-12)
    assert result["n"] == 5
    assert result["n_events"] == 3
    assert result["n_censored"] == 2
    assert result["median"] == 4


# ---------------------------------------------------------------------------
# Censoring matters (D4): the same durations, all observed, give a
# DIFFERENT curve — alive lines shift the curve, never vanish from it.
# ---------------------------------------------------------------------------

def test_km_curve_censoring_changes_the_curve():
    censored = km_curve([(1, True), (2, True), (3, False), (4, True), (5, False)])
    all_observed = km_curve([(1, True), (2, True), (3, True), (4, True), (5, True)])

    assert censored["times"] == [1, 2, 4]
    assert censored["survival"] == pytest.approx([0.8, 0.6, 0.3], abs=1e-12)

    assert all_observed["times"] == [1, 2, 3, 4, 5]
    assert all_observed["survival"] == pytest.approx(
        [0.8, 0.6, 0.4, 0.2, 0.0], abs=1e-12
    )
    assert all_observed["median"] == 3  # 0.4 <= 0.5 first reached at t=3

    # different curve, full stop: different length, and where both have a
    # t=4 row the survival value itself differs (0.3 vs 0.2).
    assert len(censored["times"]) != len(all_observed["times"])
    assert censored["survival"] != all_observed["survival"][:3]
    assert censored["median"] == 4
    assert censored["median"] != all_observed["median"]


def test_km_curve_all_censored_never_reaches_a_median():
    result = km_curve([(d, False) for d in (1, 2, 3, 4, 5)])
    assert result["times"] == []
    assert result["survival"] == []
    assert result["n"] == 5
    assert result["n_events"] == 0
    assert result["n_censored"] == 5
    assert result["median"] is None


# ---------------------------------------------------------------------------
# mh_rate_ratio: the mandatory hand-computed example (item 4) — an exact
# Fraction check that it lands on 10/7, plus the plain-float form.
# ---------------------------------------------------------------------------

def test_mh_rate_ratio_hand_computed_example():
    strata = [
        (2, 100, 1, 100),   # stratum 1: d_a, days_a, d_h, days_h
        (1, 50, 2, 100),    # stratum 2
    ]
    result = mh_rate_ratio(strata)

    numerator = Fraction(2, 1) * Fraction(100, 200) + Fraction(1, 1) * Fraction(100, 150)
    denominator = Fraction(1, 1) * Fraction(100, 200) + Fraction(2, 1) * Fraction(50, 150)
    exact = numerator / denominator
    assert exact == Fraction(10, 7)

    assert result == pytest.approx(float(Fraction(10, 7)), abs=1e-9)
    assert result == pytest.approx(1.4285714, abs=1e-6)


def test_mh_rate_ratio_skips_zero_exposure_strata():
    with_noise = mh_rate_ratio([(2, 100, 1, 100), (1, 50, 2, 100), (99, 0, 99, 0)])
    without_noise = mh_rate_ratio([(2, 100, 1, 100), (1, 50, 2, 100)])
    assert with_noise == pytest.approx(without_noise, abs=1e-12)


def test_mh_rate_ratio_none_when_denominator_is_zero():
    assert mh_rate_ratio([]) is None
    assert mh_rate_ratio([(5, 100, 0, 100)]) is None  # d_h=0 everywhere
    assert mh_rate_ratio([(5, 0, 5, 0)]) is None       # only zero-exposure strata


# ---------------------------------------------------------------------------
# age_deciles: 12-item list with duplicates, hand-verified bucket-by-bucket
# (item 5). Values are deliberately NOT pre-sorted so a bug that re-sorts
# ties by value alone (losing input order) would be caught.
# ---------------------------------------------------------------------------

def test_age_deciles_twelve_items_with_duplicates():
    ages = [5.0, 1.0, 5.0, 2.0, 3.0, 9.0, 4.0, 6.0, 7.0, 8.0, 1.0, 10.0]
    #  idx:   0    1    2    3    4    5    6    7    8    9   10    11

    result = age_deciles(ages)

    # rank order (value, ties by input position): idx1(1), idx10(1),
    # idx3(2), idx4(3), idx6(4), idx0(5), idx2(5), idx7(6), idx8(7),
    # idx9(8), idx5(9), idx11(10). n=12,k=10 -> buckets 0,1 hold 2 items,
    # buckets 2-9 hold 1 each (the extra always lands on the low end).
    expected = [3, 0, 4, 1, 1, 8, 2, 5, 6, 7, 0, 9]
    assert result == expected

    sizes = Counter(result)
    assert set(sizes) == set(range(10))
    assert max(sizes.values()) - min(sizes.values()) <= 1
    assert sizes[0] == 2 and sizes[1] == 2
    assert all(sizes[b] == 1 for b in range(2, 10))


def test_age_deciles_ties_keep_stable_input_order():
    ages = [7.0, 7.0, 7.0]  # three equal values
    # n=3,k=10: base=0, extra=3 -> buckets 0,1,2 get exactly one item
    # each, assigned in input order (the tie-break under test).
    assert age_deciles(ages) == [0, 1, 2]


# ---------------------------------------------------------------------------
# Integration test on the D16 fixture (item 6): derive (duration, observed)
# pairs from the real replay() event stream + the fixture's pinned commit
# dates, then run km_curve on them.
# ---------------------------------------------------------------------------

def _fixture_observations(root):
    """(duration_days, event_observed) for every line ever born in the
    fixture, read off replay()'s on_commit/on_hunk streams (the WS-R1.2
    seam) plus the commit dates replay() already reports. Test-only glue —
    campanile/survival.py itself never imports campanile.replay."""
    commits: dict[int, Commit] = {}
    events: list[dict] = []
    replay(str(root), "HEAD", lambda i, c, t, s: commits.__setitem__(i, c),
           events.append)

    def day(commit_index):
        return date.fromisoformat(commits[commit_index].date[:10])

    born_at: dict[int, int] = {}
    for e in events:
        if e["born"]:
            born_at[e["commit_index"]] = born_at.get(e["commit_index"], 0) + e["born"]

    deaths_of: dict[int, list[int]] = {}
    for e in events:
        for birth_idx in e["killed"]:
            deaths_of.setdefault(birth_idx, []).append(e["commit_index"])

    pin_day = day(max(commits))  # the fixture's LAST commit (D16/WS-R1.3 pin)

    observations = []
    for birth_idx, born in born_at.items():
        b_day = day(birth_idx)
        deaths = deaths_of.get(birth_idx, [])
        for death_idx in deaths:
            observations.append((float((day(death_idx) - b_day).days), True))
        for _ in range(born - len(deaths)):
            observations.append((float((pin_day - b_day).days), False))
    return observations


def test_km_curve_fixture_integration(tmp_path):
    exp = build_fixture_repo(tmp_path)
    observations = _fixture_observations(tmp_path)

    assert len(observations) == 22 == exp["total_births"]
    n_events = sum(1 for _, observed in observations if observed)
    n_censored = len(observations) - n_events
    assert n_events == 5 == exp["total_deaths"]
    assert n_censored == 17

    # the same-day death (sameday.py, case 9): born and killed within the
    # same calendar day -> duration 0.0, observed=True.
    assert (0.0, True) in observations

    result = km_curve(observations)
    assert result["n"] == 22
    assert result["n_events"] == 5
    assert result["n_censored"] == 17
    # all 5 deaths cluster in the fixture's first few weeks of 2024 while
    # 17 lines are still alive, censored roughly a year later at the pin —
    # survival never drops anywhere near <= 0.5, so the median is never
    # reached (D4: never extrapolate past what was observed).
    assert result["median"] is None
