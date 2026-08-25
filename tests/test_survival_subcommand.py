"""`campanile survival` — WS-R2.2 item 3, D4.

Unlike repair's enrichment form, KM curves have NO age-decile
stratification and no tie-break sensitivity — km_curve's own algorithm
sorts internally (Counter + sorted, proven in test_survival.py) and does
not care about input order at all. Every number below is therefore
hand-derivable and asserted exactly, mirroring test_survival.py's own
`test_km_curve_fixture_integration` precedent but per-cohort instead of
pooled across all three.
"""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import pytest
from fixture_repo import build_fixture_repo

from campanile import lines as L
from campanile.fence import scan_bytes
from campanile.lineage import collect, compute_survival

ROOT = Path(__file__).resolve().parents[1]


# ---------------------------------------------------------------------------
# compute_survival() — exact values on the D16 fixture
# ---------------------------------------------------------------------------

def test_survival_generative_cohort_exact(tmp_path):
    """5 generative-born lines (births_by_class["generative"] == 5):
    4 censored + 1 death (Death C, duration 7.0). At t=7.0, at_risk=5
    (every duration >= 7.0 except none — all 5 durations ARE >= 7.0,
    since the shortest of the 4 censored ones is ~296 days), 1 death ->
    S = 1 - 1/5 = 0.8. 0.8 > 0.5, so the median is never reached — every
    subsequent time has zero further deaths in this cohort."""
    exp = build_fixture_repo(tmp_path)
    data = collect(str(tmp_path), exp["head"])
    s = compute_survival(data)
    gen = s["cohorts"]["generative"]

    assert gen["n"] == 5 == exp["births_by_class"]["generative"]
    assert gen["n_events"] == 1
    assert gen["n_censored"] == 4
    assert gen["median"] is None
    assert gen["km_times"] == [7.0]
    assert gen["km_survival"] == pytest.approx([0.8])
    # max_duration is the longest-lived generative line — birth@3
    # (same.py, 2024-01-15), the EARLIEST generative birth, censored at
    # the pin (2025-01-10): 361 days.
    assert gen["max_duration"] == pytest.approx(361.0)


def test_survival_mechanical_cohort_is_empty(tmp_path):
    """births_by_class["mechanical"] == 0 in the D16 fixture — an empty
    cohort must not crash (no max() on an empty sequence) and must
    report n=0 plainly."""
    exp = build_fixture_repo(tmp_path)
    data = collect(str(tmp_path), exp["head"])
    s = compute_survival(data)
    mech = s["cohorts"]["mechanical"]
    assert mech == {"n": 0, "n_events": 0, "n_censored": 0, "median": None,
                    "max_duration": None, "km_times": [], "km_survival": []}


def test_survival_neither_cohort_exact(tmp_path):
    """17 "neither"-born lines: 13 censored + 4 deaths (Death A=5.0,
    B=5.0, D=4.0, E=0.0). Times in ascending order: 0.0 (1 death),
    4.0 (1 death), 5.0 (2 tied deaths).

    at t=0.0: at_risk = 17 (every duration >= 0.0), 1 death ->
      S = 1 - 1/17 = 16/17.
    at t=4.0: at_risk = 17 - 1 (the t=0.0 observation is now < 4.0) = 16,
      1 death -> S = 16/17 * (1 - 1/16) = 16/17 * 15/16 = 15/17.
    at t=5.0: at_risk = 17 - 2 (t=0.0 and t=4.0 both < 5.0) = 15,
      2 deaths -> S = 15/17 * (1 - 2/15) = 15/17 * 13/15 = 13/17.
    None of these reach <= 0.5 (13/17 ~= 0.7647), so median is never
    reached."""
    exp = build_fixture_repo(tmp_path)
    data = collect(str(tmp_path), exp["head"])
    s = compute_survival(data)
    neither = s["cohorts"]["neither"]

    assert neither["n"] == 17
    assert neither["n_events"] == 4
    assert neither["n_censored"] == 13
    assert neither["median"] is None
    assert neither["km_times"] == [0.0, 4.0, 5.0]
    assert neither["km_survival"] == pytest.approx([16 / 17, 15 / 17, 13 / 17])
    # max_duration: the longest-lived "neither" line — birth@0
    # (CLAUDE.md, 2024-01-01), the EARLIEST commit in the whole fixture:
    # 375 days to the 2025-01-10 pin.
    assert neither["max_duration"] == pytest.approx(375.0)


def test_survival_cohorts_partition_all_observations(tmp_path):
    exp = build_fixture_repo(tmp_path)
    data = collect(str(tmp_path), exp["head"])
    s = compute_survival(data)
    total_n = sum(c["n"] for c in s["cohorts"].values())
    total_events = sum(c["n_events"] for c in s["cohorts"].values())
    assert total_n == 22 == exp["total_births"]
    assert total_events == 5 == exp["total_deaths"]
    assert s["epoch"] == "identity_v1_author"
    assert s["schema"] == "campanile-survival/v1"


# ---------------------------------------------------------------------------
# The "median reached" branch (SURV_MEDIAN, not _NR) and the zero-agent
# NO_AGENT_LINES branch, both from ONE tiny synthetic repo: 2 commits,
# alice births 1 line, bob replaces it 4 days later. The "neither" cohort
# then has 2 observations, (4.0, True) and (0.0, False) — at t=4.0,
# at_risk=1 (the 0.0-duration censored line is excluded, its duration <
# 4.0), 1 death -> S = 0.0 <= 0.5, median REACHED at t=4.
# ---------------------------------------------------------------------------

def _build_no_agent_repo(root):
    import os
    subprocess.run(["git", "-c", "init.defaultBranch=main", "init", "-q",
                    str(root)], check=True, capture_output=True)

    def commit(msg, who, when):
        env = {**os.environ, "GIT_AUTHOR_NAME": who, "GIT_AUTHOR_EMAIL": f"{who}@x",
               "GIT_AUTHOR_DATE": when, "GIT_COMMITTER_NAME": who,
               "GIT_COMMITTER_EMAIL": f"{who}@x", "GIT_COMMITTER_DATE": when}
        subprocess.run(["git", "-C", str(root), "add", "-A"], check=True,
                       capture_output=True)
        subprocess.run(["git", "-C", str(root), "commit", "-q", "-m", msg],
                       check=True, capture_output=True, env=env)

    (root / "a.py").write_text("x = 1\n")
    commit("c0", "alice", "2024-01-01T00:00:00Z")
    (root / "a.py").write_text("x = 2\n")
    commit("c1", "bob", "2024-01-05T00:00:00Z")
    return subprocess.run(["git", "-C", str(root), "rev-parse", "HEAD"],
                          check=True, capture_output=True, text=True).stdout.strip()


def test_survival_median_reached_branch(tmp_path):
    head = _build_no_agent_repo(tmp_path)
    data = collect(str(tmp_path), head)
    s = compute_survival(data)
    neither = s["cohorts"]["neither"]
    assert neither["n"] == 2
    assert neither["n_events"] == 1
    assert neither["median"] == 4.0

    report = L.render_survival_report(s, repo_name="noagent", pin=head, version="1.1.0")
    assert "KM median lifetime, neither: 4 days" in report
    assert "KM median not reached" not in report   # the _NR branch did NOT fire
    assert scan_bytes(report.encode()) == []


def test_survival_zero_agent_renders_no_agent_lines(tmp_path):
    head = _build_no_agent_repo(tmp_path)
    data = collect(str(tmp_path), head)
    s = compute_survival(data)
    assert s["cohorts"]["generative"]["n"] == 0

    report = L.render_survival_report(s, repo_name="noagent", pin=head, version="1.1.0")
    assert L.NO_AGENT_LINES in report
    assert scan_bytes(report.encode()) == []


def test_survival_mechanical_empty_cohort_renders_nothing_for_it(tmp_path):
    """Distinguishes the two empty-cohort cases: generative-empty gets
    NO_AGENT_LINES (item 4's named case); mechanical-empty renders
    nothing for that cohort specifically (no licensed vocabulary for it,
    and "simply render the numbers that exist" licenses silence over
    fabricated prose)."""
    exp = build_fixture_repo(tmp_path)
    data = collect(str(tmp_path), exp["head"])
    s = compute_survival(data)
    report = L.render_survival_report(s, repo_name="fx", pin=exp["head"], version="1.1.0")
    assert "mechanical" not in report
    assert L.NO_AGENT_LINES not in report   # generative cohort is non-empty here
    assert scan_bytes(report.encode()) == []


# ---------------------------------------------------------------------------
# Renderer laws + CLI --json
# ---------------------------------------------------------------------------

def test_render_survival_report_passes_fence_and_has_censor_law(tmp_path):
    exp = build_fixture_repo(tmp_path)
    data = collect(str(tmp_path), exp["head"])
    s = compute_survival(data)
    report = L.render_survival_report(s, repo_name="fx", pin=exp["head"], version="1.1.0")
    assert L.SURV_HEADER in report
    assert L.SURV_CENSOR in report
    assert scan_bytes(report.encode()) == []


def test_render_survival_report_deterministic(tmp_path):
    exp = build_fixture_repo(tmp_path)
    data = collect(str(tmp_path), exp["head"])
    s = compute_survival(data)
    a = L.render_survival_report(s, repo_name="fx", pin=exp["head"], version="1.1.0")
    b = L.render_survival_report(s, repo_name="fx", pin=exp["head"], version="1.1.0")
    assert a == b


def _run_cli(*args, cwd):
    return subprocess.run([sys.executable, "-m", "campanile", *args],
                          capture_output=True, text=True, cwd=cwd)


def test_cli_survival_json_matches_compute_survival_exactly(tmp_path):
    exp = build_fixture_repo(tmp_path)
    data = collect(str(tmp_path), exp["head"])
    direct = compute_survival(data)

    r = _run_cli("survival", str(tmp_path), "--json", cwd=ROOT)
    assert r.returncode == 0, r.stderr
    got = json.loads(r.stdout)
    assert got == direct


def test_cli_survival_json_is_pure_json_no_prose(tmp_path):
    exp = build_fixture_repo(tmp_path)
    r = _run_cli("survival", str(tmp_path), "--json", cwd=ROOT)
    assert r.returncode == 0, r.stderr
    json.loads(r.stdout)
    assert L.SURV_HEADER not in r.stdout


def test_cli_survival_human_readable_prints_prose(tmp_path):
    exp = build_fixture_repo(tmp_path)
    r = _run_cli("survival", str(tmp_path), cwd=ROOT)
    assert r.returncode == 0, r.stderr
    assert L.SURV_HEADER in r.stdout
    with pytest.raises(json.JSONDecodeError):
        json.loads(r.stdout)


def test_cli_survival_deterministic_across_two_subprocess_runs(tmp_path):
    exp = build_fixture_repo(tmp_path)
    a = _run_cli("survival", str(tmp_path), cwd=ROOT)
    b = _run_cli("survival", str(tmp_path), cwd=ROOT)
    assert a.returncode == b.returncode == 0
    assert a.stdout == b.stdout
