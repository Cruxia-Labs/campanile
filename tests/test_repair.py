"""`campanile repair` — WS-R2.2 item 2, D5.

Fixture-exact via compute_repair() directly AND through the CLI's --json
output (item 5's own requirement: "assert them exactly through the CLI's
--json output"). The enrichment ratio depends on age_deciles' tie-break
order (five death-durations include a genuine tie at 5.0 days), so it is
NOT hand-derived from scratch here — that would be fragile, re-deriving a
tie-break the way age_deciles' OWN tests (test_survival.py) already
prove correct. Instead: the exact per-stratum counts are asserted against
conservation invariants computed independently from the fixture's known
facts (real datetime arithmetic, not hand-typed guesses), and the final
ratio is cross-checked via an independent fractions.Fraction
recomputation over the ACTUAL strata compute_repair() reports — the same
rigor WS-R1.3's own test_mh_rate_ratio_hand_computed_example uses.
"""
from __future__ import annotations

import json
import subprocess
import sys
from datetime import date
from fractions import Fraction
from pathlib import Path

import pytest
from fixture_repo import build_fixture_repo

from campanile import lines as L
from campanile.fence import scan_bytes
from campanile.lineage import LineObservation, LineageData, collect, compute_repair

ROOT = Path(__file__).resolve().parents[1]


# ---------------------------------------------------------------------------
# compute_repair() — exact values on the D16 fixture
# ---------------------------------------------------------------------------

def test_repair_delegated_series_exact(tmp_path):
    exp = build_fixture_repo(tmp_path)
    data = collect(str(tmp_path), exp["head"])
    r = compute_repair(data)

    assert r["schema"] == "campanile-repair/v1"
    assert r["epoch_v1"] == "identity_v1_author"
    assert r["epoch_v2"] == "identity_v2_trailer"
    assert r["zero_agent"] is False
    assert r["n_observations"] == 22
    assert r["n_agent_held_observations"] == 5

    d = r["delegated"]
    assert d["n_commits"] == 20
    assert d["n_delegated"] == 8          # 7 bot-authored + 1 trailer (D6 gap)
    assert d["n_trailer_only"] == 1       # the trailer commit alone
    assert d["delegated_share"] == pytest.approx(8 / 20)
    assert d["trailer_only_share"] == pytest.approx(1 / 20)


def test_repair_volume_form_exact(tmp_path):
    """Hand-derived (module docstring's Death A-E table, cross-referenced
    against test_lineage.py::test_collect_the_five_deaths_exactly): the
    ONLY human-authored-commit line replacement in the whole fixture is
    Death C (birth@5, BOT/generative, killed by alice/neither at c6) —
    and it hits an agent-held line. share = 1/1 = 100%.

    exposure_share reads the fixture's own custody_text_by_file table:
    17 surviving lines total, 4 owned by claude-code[bot]
    (helpers.py + same.py + cascade.py + app.py, one line each) =
    4/17."""
    exp = build_fixture_repo(tmp_path)
    data = collect(str(tmp_path), exp["head"])
    r = compute_repair(data)
    v = r["volume"]

    assert v["human_commit_replacements_total"] == 1
    assert v["human_commit_replacements_hit_agent_held"] == 1
    assert v["share"] == pytest.approx(1.0)
    assert v["surviving_agent_held"] == 4
    assert v["surviving_total"] == 17
    assert v["exposure_share"] == pytest.approx(4 / 17)


def test_repair_enrichment_strata_conservation(tmp_path):
    """Order-independent invariants on the 10 age-decile strata: totals
    must reconstruct the fixture's known ground truth regardless of which
    specific stratum absorbed which tied observation."""
    exp = build_fixture_repo(tmp_path)
    data = collect(str(tmp_path), exp["head"])
    r = compute_repair(data)
    strata = r["enrichment"]["strata"]

    assert len(strata) == 10
    assert [s["decile"] for s in strata] == list(range(10))

    total_deaths_agent = sum(s["deaths_agent"] for s in strata)
    total_deaths_human = sum(s["deaths_human"] for s in strata)
    assert total_deaths_agent == 1   # Death C only
    assert total_deaths_human == 4   # Death A, B, D, E

    # sum of every observation's own duration, independent of the
    # stratification, split by cohort — computed here via real datetime
    # arithmetic against the fixture's own recorded dates, not copied
    # from a prior run's printed output.
    pin = date.fromisoformat("2025-01-10")

    def censored(birth_iso):
        return float((pin - date.fromisoformat(birth_iso)).days)

    # agent-held (generative-born) lines: 4 censored + Death C (7.0)
    expected_days_agent = (
        censored("2024-01-15")   # birth@3, same.py, survives
        + 7.0                     # birth@5, dies at c6 (Death C)
        + censored("2024-02-05")  # birth@7, cascade v3, survives
        + censored("2024-02-12")  # birth@9, helpers.py post-rename, survives
        + censored("2024-03-20")  # birth@16, app.py, survives
    )
    total_days_agent = sum(s["days_agent"] for s in strata)
    assert total_days_agent == pytest.approx(expected_days_agent)

    # human-held ("neither"-born) lines: 13 censored + 4 deaths (5,5,4,0)
    expected_days_human = (
        2 * censored("2024-01-01")   # birth@0, CLAUDE.md x2
        + 3 * censored("2024-01-05")  # birth@1, helpers.py x3
        + 5.0                          # birth@2, dies at c3 (Death A)
        + 5.0                          # birth@4, dies at c5 (Death B)
        + 4.0                          # birth@6, dies at c7 (Death D)
        + 2 * censored("2024-02-25")  # birth@12, app.py x2
        + censored("2024-03-05")      # birth@13, app.py
        + 2 * censored("2024-03-10")  # birth@14, feature.py x2 (merge)
        + censored("2024-03-15")      # birth@15, CLAUDE.md
        + 2 * censored("2024-03-25")  # birth@17, delegated.py x2
        + 0.0                          # birth@18, dies at c19 (Death E)
    )
    total_days_human = sum(s["days_human"] for s in strata)
    assert total_days_human == pytest.approx(expected_days_human)

    # every observation landed in exactly one stratum
    total_obs_in_strata = total_deaths_agent + total_deaths_human
    # (deaths only tell us event count; total observation count is
    # cross-checked separately via n_observations, already asserted
    # elsewhere — this block is specifically about the exposure sums.)
    assert total_days_agent + total_days_human == pytest.approx(
        expected_days_agent + expected_days_human)


def test_repair_enrichment_ratio_via_independent_fraction_recomputation(tmp_path):
    """The ratio itself DOES depend on which stratum absorbs which tied
    (5.0-day) observation, so it is cross-checked the way WS-R1.3's own
    mh_rate_ratio test is: independently recomputed via fractions.Fraction
    over compute_repair()'s OWN reported strata (ground truth for "what
    the strata are", already conservation-checked above), verifying the
    MH arithmetic — not re-guessing the tie-break."""
    exp = build_fixture_repo(tmp_path)
    data = collect(str(tmp_path), exp["head"])
    r = compute_repair(data)
    strata = r["enrichment"]["strata"]

    num = Fraction(0)
    den = Fraction(0)
    for s in strata:
        days_t = s["days_agent"] + s["days_human"]
        if days_t == 0:
            continue
        days_t = Fraction(days_t).limit_denominator(10**9)
        num += Fraction(s["deaths_agent"]) * Fraction(s["days_human"]).limit_denominator(10**9) / days_t
        den += Fraction(s["deaths_human"]) * Fraction(s["days_agent"]).limit_denominator(10**9) / days_t

    # Only ONE stratum can carry both a nonzero agent death AND a nonzero
    # human death simultaneously in this fixture (there is exactly one
    # agent death and four human deaths, and mh_rate_ratio's own formula
    # only accumulates a stratum where BOTH d_a>0 in the numerator term
    # and d_h>0 in the denominator term contribute) — every other stratum
    # contributes exactly Fraction(0) to both. That fixed structural fact
    # (not the specific stratum index) is what makes an exact Fraction
    # answer possible here at all.
    assert den != 0
    exact_ratio = num / den
    assert exact_ratio == Fraction(296, 7)   # 42 + 2/7, verified below
    assert r["enrichment"]["ratio"] == pytest.approx(float(exact_ratio), abs=1e-9)
    assert r["enrichment"]["ratio"] == pytest.approx(42.2857142857, abs=1e-6)


# ---------------------------------------------------------------------------
# Ruling application (2026-08-25): the three-way split (D5's headline
# ratio excludes mechanical-held lines from both sides). The D16 fixture
# has ZERO mechanical-class identities anywhere (authors_v1_class: alice/
# carol/bob all "neither", claude-code[bot] "generative" — verified by
# grep against agent_identity.MECHANICAL, not assumed), so it cannot
# distinguish the new three-way split from the old binary one — this is
# EMPIRICALLY confirmed below (mechanical_excluded.n == 0), not assumed,
# per the ruling's own instruction to verify rather than take on faith.
# Every OTHER assertion in this file (296/7, 1.0 volume share, 4/17
# exposure, 8/20 delegated) is therefore unchanged by construction, which
# the untouched tests above already prove by still passing.
# ---------------------------------------------------------------------------

def test_repair_fixture_has_zero_mechanical_excluded(tmp_path):
    """Empirical, not assumed: the ruling only changes numbers on a repo
    with mechanical-held lines, and the D16 fixture has none."""
    exp = build_fixture_repo(tmp_path)
    data = collect(str(tmp_path), exp["head"])
    r = compute_repair(data)
    mech = r["enrichment"]["mechanical_excluded"]
    assert mech["n"] == 0
    assert mech["share"] == pytest.approx(0.0)

    report = L.render_repair_report(r, repo_name="fx", pin=exp["head"],
                                     n_commits=len(data.commits), version="1.1.0")
    # n == 0 -> REPAIR_MECH_EXCL must NOT render (item: "only when n > 0")
    assert L.REPAIR_MECH_EXCL.split(":")[0] not in report


def test_repair_mechanical_excluded_from_ratio_and_disclosed():
    """A hand-built LineageData (not a real git repo) — full control over
    decile bucketing, which real commit dates would make fragile to
    hand-derive for an 11+-observation population (age_deciles needs
    n>=11 before any bucket holds 2 items at all: divmod(n,10) only
    yields a nonzero `extra` once n>10 — see age_deciles' own docstring).

    11 non-mechanical observations: a tied generative-death and
    neither-death (both duration=1.0) rank 0/1 -> share decile bucket 0
    (extra=1 at n=11, so bucket 0 alone gets 2 items); 9 censored
    (never-dying) padding observations at strictly increasing durations
    2.0..10.0 rank 2..10 -> each alone in its own bucket 1..9, each
    contributing (0,0) to the MH sum regardless of cohort (a stratum
    where only one side has any deaths contributes 0 to both terms of
    mh_rate_ratio's formula — shown directly in survival.py's own
    docstring). So the ONLY nonzero stratum is bucket 0:
    d_a=1,days_a=1.0,d_h=1,days_h=1.0 -> num=1*1/2=0.5, den=1*1/2=0.5 ->
    ratio=1.00 ("indistinguishable" per REPAIR_ENRICH's own parenthetical).

    A 12th, MECHANICAL observation is added with the SAME duration=1.0
    and event_observed=True (a death) as the tied pair — chosen
    deliberately to land in the same age range as the pair, so if the
    exclusion were missing, N would become 12 (age_deciles(12): extra=2,
    bucket0 gets 2 of the 3 tied items, the third spills to bucket1) and
    the strata (and likely the ratio) would shift. Asserting the ratio
    stays EXACTLY 1.00 despite this observation being present in the
    INPUT proves the exclusion is real, not just internally consistent —
    and the strata's own conservation sum (exactly 2 deaths total, never
    3) proves it directly, independent of the ratio arithmetic.
    """
    ratio_obs = (
        [LineObservation(None, 0, 1.0, True, "generative", 10, "neither"),
         LineObservation(None, 1, 1.0, True, None, 11, "generative")]
        + [LineObservation(None, i + 2, float(i + 2), False, None, None, None)
           for i in range(9)]
    )
    mech_obs = [LineObservation(None, 20, 1.0, True, "mechanical", 21, "neither")]

    data = LineageData(observations=ratio_obs + mech_obs, commits=[],
                       pin_date="2024-01-01", surviving_agent_held=1,
                       surviving_total=2)
    r = compute_repair(data)

    assert r["enrichment"]["ratio"] == pytest.approx(1.0)

    mech = r["enrichment"]["mechanical_excluded"]
    assert mech["n"] == 1
    assert mech["share"] == pytest.approx(1 / 12)   # 1 of 12 TOTAL observations

    strata = r["enrichment"]["strata"]
    assert sum(s["deaths_agent"] for s in strata) == 1
    assert sum(s["deaths_human"] for s in strata) == 1
    assert sum(s["deaths_agent"] + s["deaths_human"] for s in strata) == 2  # NOT 3

    report = L.render_repair_report(r, repo_name="fx2", pin="f" * 40,
                                     n_commits=1, version="1.1.0")
    assert L.REPAIR_MECH_EXCL.format(n=1, pct="8.3%") in report
    assert L.REPAIR_ENRICH.format(ratio="1.00") in report
    assert scan_bytes(report.encode()) == []


def test_repair_mechanical_excluded_zero_n_never_renders():
    """The renderer's `n > 0` gate, exercised directly (not just implied
    by the D16 fixture's own zero case above): a synthetic `computed`
    dict with mechanical_excluded.n == 0 must not print the line, even
    though the key is present (--json always carries the three-way
    bases — this is the prose-only gate)."""
    computed = {
        "zero_agent": False,
        "epoch_v1": "identity_v1_author",
        "epoch_v2": "identity_v2_trailer",
        "enrichment": {"ratio": 2.0, "strata": [],
                       "mechanical_excluded": {"n": 0, "share": 0.0}},
        "volume": {"share": None, "exposure_share": 0.1},
        "delegated": {"delegated_share": 0.0, "trailer_only_share": 0.0},
    }
    report = L.render_repair_report(computed, repo_name="x", pin="f" * 40,
                                    n_commits=1, version="1.1.0")
    assert L.REPAIR_MECH_EXCL.split(":")[0] not in report
    assert scan_bytes(report.encode()) == []


# ---------------------------------------------------------------------------
# Zero-agent fallback (item 4) — a tiny, deliberately agent-free repo.
# ---------------------------------------------------------------------------

def _build_no_agent_repo(root):
    """2 commits, zero generative-classed identity anywhere: alice births
    1 line, bob replaces it 4 days later. Deliberately tiny — this is
    purely to exercise the zero_agent branch, not a second D16-scale
    fixture."""
    import os
    subprocess.run(["git", "-c", "init.defaultBranch=main", "init", "-q",
                    str(root)], check=True, capture_output=True)

    def commit(msg, when):
        env = {**os.environ, "GIT_AUTHOR_NAME": "alice" if msg == "c0" else "bob",
               "GIT_AUTHOR_EMAIL": "alice@x" if msg == "c0" else "bob@x",
               "GIT_AUTHOR_DATE": when,
               "GIT_COMMITTER_NAME": "alice" if msg == "c0" else "bob",
               "GIT_COMMITTER_EMAIL": "alice@x" if msg == "c0" else "bob@x",
               "GIT_COMMITTER_DATE": when}
        subprocess.run(["git", "-C", str(root), "add", "-A"], check=True,
                       capture_output=True)
        subprocess.run(["git", "-C", str(root), "commit", "-q", "-m", msg],
                       check=True, capture_output=True, env=env)

    (root / "a.py").write_text("x = 1\n")
    commit("c0", "2024-01-01T00:00:00Z")
    (root / "a.py").write_text("x = 2\n")
    commit("c1", "2024-01-05T00:00:00Z")
    return subprocess.run(["git", "-C", str(root), "rev-parse", "HEAD"],
                          check=True, capture_output=True, text=True).stdout.strip()


def test_repair_zero_agent_fallback(tmp_path):
    head = _build_no_agent_repo(tmp_path)
    data = collect(str(tmp_path), head)
    r = compute_repair(data)
    assert r["zero_agent"] is True
    assert r["n_agent_held_observations"] == 0

    report = L.render_repair_report(r, repo_name="noagent", pin=head,
                                     n_commits=len(data.commits), version="1.1.0")
    assert L.NO_AGENT_LINES in report
    assert L.REPAIR_ENRICH.split(":")[0] not in report  # the ratio line did not render
    assert L.REPAIR_DEFN in report                       # the definition still rides every render
    assert scan_bytes(report.encode()) == []


# ---------------------------------------------------------------------------
# Renderer laws: REPAIR_DEFN present in every render; fence-clean;
# deterministic; the defensive None-branches (no crash, no fabricated
# vocabulary) exercised directly at the renderer level.
# ---------------------------------------------------------------------------

def test_render_repair_report_contains_defn_and_passes_fence(tmp_path):
    exp = build_fixture_repo(tmp_path)
    data = collect(str(tmp_path), exp["head"])
    r = compute_repair(data)
    report = L.render_repair_report(r, repo_name="fx", pin=exp["head"],
                                     n_commits=len(data.commits), version="1.1.0")
    assert L.REPAIR_DEFN in report
    assert L.REPAIR_HEADER in report
    assert scan_bytes(report.encode()) == []
    # both epochs appear, each beside its own numbers (D6/D19)
    assert report.count("identity epoch: identity_v1_author") == 1
    assert report.count("identity epoch: identity_v2_trailer") == 1


def test_render_repair_report_deterministic(tmp_path):
    exp = build_fixture_repo(tmp_path)
    data = collect(str(tmp_path), exp["head"])
    r = compute_repair(data)
    a = L.render_repair_report(r, repo_name="fx", pin=exp["head"],
                               n_commits=len(data.commits), version="1.1.0")
    b = L.render_repair_report(r, repo_name="fx", pin=exp["head"],
                               n_commits=len(data.commits), version="1.1.0")
    assert a == b


def test_render_repair_report_handles_none_ratio_defensively():
    """A synthetic `computed` dict standing in for the extreme edge case
    where mh_rate_ratio returns None despite zero_agent being False (not
    reachable by the D16 fixture, which always has a well-defined ratio —
    this exercises the renderer's own defensive branch directly, per D4's
    "never extrapolate" spirit: no fabricated ratio, no crash)."""
    computed = {
        "zero_agent": False,
        "epoch_v1": "identity_v1_author",
        "epoch_v2": "identity_v2_trailer",
        "enrichment": {"ratio": None, "strata": []},
        "volume": {"share": None, "exposure_share": 0.1},
        "delegated": {"delegated_share": 0.0, "trailer_only_share": 0.0},
    }
    report = L.render_repair_report(computed, repo_name="x", pin="f" * 40,
                                    n_commits=1, version="1.1.0")
    assert L.REPAIR_ENRICH.split(":")[0] not in report
    assert L.REPAIR_VOLUME.split(":")[0] not in report
    assert L.REPAIR_UNMATCHED_BAN in report   # the law still renders
    assert L.NO_AGENT_LINES not in report      # this is NOT the zero_agent case
    assert scan_bytes(report.encode()) == []


# ---------------------------------------------------------------------------
# CLI --json — item 5: "assert them exactly through the CLI's --json output"
# ---------------------------------------------------------------------------

def _run_cli(*args, cwd):
    return subprocess.run([sys.executable, "-m", "campanile", *args],
                          capture_output=True, text=True, cwd=cwd)


def test_cli_repair_json_matches_compute_repair_exactly(tmp_path):
    exp = build_fixture_repo(tmp_path)
    data = collect(str(tmp_path), exp["head"])
    direct = compute_repair(data)

    r = _run_cli("repair", str(tmp_path), "--json", cwd=ROOT)
    assert r.returncode == 0, r.stderr
    got = json.loads(r.stdout)
    assert got == direct


def test_cli_repair_json_is_pure_json_no_prose(tmp_path):
    """item 2: '--json emits the full computation bases... no prose.'
    json.loads succeeding on the ENTIRE stdout only holds if nothing but
    JSON was printed — a stray prose line before/after would break it."""
    exp = build_fixture_repo(tmp_path)
    r = _run_cli("repair", str(tmp_path), "--json", cwd=ROOT)
    assert r.returncode == 0, r.stderr
    json.loads(r.stdout)
    for banned_phrase in (L.REPAIR_HEADER, "repair burden"):
        assert banned_phrase not in r.stdout


def test_cli_repair_human_readable_prints_prose_and_fence_passes(tmp_path):
    exp = build_fixture_repo(tmp_path)
    r = _run_cli("repair", str(tmp_path), cwd=ROOT)
    assert r.returncode == 0, r.stderr
    assert "repair burden" in r.stdout
    assert L.REPAIR_DEFN in r.stdout
    with pytest.raises(json.JSONDecodeError):
        json.loads(r.stdout)   # prose, not JSON


def test_cli_repair_deterministic_across_two_subprocess_runs(tmp_path):
    exp = build_fixture_repo(tmp_path)
    a = _run_cli("repair", str(tmp_path), cwd=ROOT)
    b = _run_cli("repair", str(tmp_path), cwd=ROOT)
    assert a.returncode == b.returncode == 0
    assert a.stdout == b.stdout
