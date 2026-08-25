"""`campanile efficacy` — WS-R2.3, D11.

Every number below was hand-derived from the D16 fixture's own history
THEN cross-checked live against the real `git log -S` output (this
module's own probe, run before any assertion was written) — the same
evidentiary bar test_repair.py / test_survival_subcommand.py already
hold themselves to.

Canonical needle: NEEDLE = "UNSAFE_CALL(" (fixture_repo.py). Full-history
`git log --no-merges -S"UNSAFE_CALL("` over the fixture returns exactly
3 commits: app_py_born (2024-02-25), app_py_pre2 (2024-03-05), both
before rule_birth's committer date (2024-03-15T00:00:00Z), and
app_py_post1 (2024-03-20), at/after it — so raw pre=2, raw post=1,
matching fixture_repo.py's own EXPECTED["needle_events_pre"/"_post"]
exactly (verified directly, not just inherited from EXPECTED's say-so).

Windows: first_event = 2024-02-25 (the earliest of the 3 events, pre or
post). pre_days = (birth - first) = (2024-03-15 - 2024-02-25) = 19.0
EXACT days (2024 is a leap year: Feb has 29 days — Feb25->Feb29 is 4
days, Feb29->Mar15 is 15, 4+15=19; confirmed via datetime subtraction,
not by hand). post_days = (pin - birth), pin = HEAD = sameday_death's
committer date 2025-01-10T18:00:00Z: (2025-01-10T18:00 - 2024-03-15T00:00)
= 301.75 EXACT days (301 full days + 18 hours = 301.75).

Total non-merge commits (`git log --no-merges`, no path restriction —
walks every commit reachable from HEAD, NOT first-parent-only, so it
also picks up the fixture's off-chain side_branch_commit at 2024-03-01,
which lands in the pre window): pre window [first, birth) = {2024-02-25,
2024-03-01, 2024-03-05} = 3. post window [birth, pin] = {2024-03-15
(rule_birth itself — a real commit, counted here even though it is not
a NEEDLE match), 2024-03-20, 2024-03-25, 2025-01-10T09:00, 2025-01-10T18:00}
= 5.

normalized_pre = 2/3 (0.6666...); normalized_post = 1/5 (0.2 exact).

Placebo: CLAUDE.md's content at HEAD is
"# Contract\n- be helpful\n- never call UNSAFE_CALL directly\n". Tokens
of length >= 6, excluding the needle (and anything containing/contained
by it): "Contract"(8), "helpful"(7), "UNSAFE_CALL"(11, EXCLUDED — it is
a substring of the needle "UNSAFE_CALL("), "directly"(8). The three
survivors are each seen exactly once — a 3-way tie broken by first
appearance in the text: "Contract" (position 0) beats "helpful" and
"directly". Placebo = "Contract".
"""
from __future__ import annotations

import json
import subprocess
import sys
import tempfile
from datetime import date
from pathlib import Path

import pytest
from fixture_repo import build_fixture_repo

from campanile import efficacy
from campanile import lines as L
from campanile.fence import scan_bytes

ROOT = Path(__file__).resolve().parents[1]
CANONICAL_NEEDLE = "UNSAFE_CALL("
CANONICAL_BORN = "2024-03-15"


def _git(root, *args: str) -> str:
    out = subprocess.run(["git", "-C", str(root), *args],
                         capture_output=True, text=True)
    return out.stdout


# ---------------------------------------------------------------------------
# Law 2 — full-clone check runs FIRST. Mirrors test_fixture_traps.py's own
# pattern exactly: `Path.as_uri()` for a real file:// URL, since a bare
# local-path clone silently ignores --depth (ok on the wrong premise).
# ---------------------------------------------------------------------------

def test_require_full_clone_refuses_shallow(tmp_path):
    build_fixture_repo(tmp_path)
    source_url = tmp_path.as_uri()
    with tempfile.TemporaryDirectory() as shallow_dir:
        subprocess.run(["git", "clone", "-q", "--depth", "1", source_url,
                        shallow_dir], check=True, capture_output=True)
        with pytest.raises(efficacy.PartialCloneError, match="shallow"):
            efficacy.require_full_clone(shallow_dir)


def test_require_full_clone_refuses_promisor_partial_clone(tmp_path):
    """A blob-less partial clone sets remote.origin.promisor=true even
    over a local file:// transport that doesn't actually honor the
    filter (git warns "filtering not recognized by server, ignoring" but
    still records the intent) — confirmed directly against this exact
    fixture before writing this assertion, not assumed from git docs."""
    build_fixture_repo(tmp_path)
    source_url = tmp_path.as_uri()
    with tempfile.TemporaryDirectory() as partial_dir:
        subprocess.run(["git", "clone", "-q", "--filter=blob:none",
                        source_url, partial_dir], capture_output=True)
        promisor = _git(partial_dir, "config", "remote.origin.promisor").strip()
        assert promisor == "true", (
            "this test's own premise (a local partial clone still sets "
            "the promisor config) did not hold -- re-derive, don't skip"
        )
        with pytest.raises(efficacy.PartialCloneError, match="promisor"):
            efficacy.require_full_clone(partial_dir)


def test_require_full_clone_passes_a_real_full_clone(tmp_path):
    build_fixture_repo(tmp_path)
    source_url = tmp_path.as_uri()
    with tempfile.TemporaryDirectory() as full_dir:
        subprocess.run(["git", "clone", "-q", source_url, full_dir],
                       check=True, capture_output=True)
        efficacy.require_full_clone(full_dir)   # must not raise


def test_measure_rule_itself_refuses_a_shallow_clone(tmp_path):
    """The check runs FIRST inside measure_rule (not just available as a
    standalone function nobody calls)."""
    build_fixture_repo(tmp_path)
    source_url = tmp_path.as_uri()
    with tempfile.TemporaryDirectory() as shallow_dir:
        subprocess.run(["git", "clone", "-q", "--depth", "1", source_url,
                        shallow_dir], check=True, capture_output=True)
        with pytest.raises(efficacy.PartialCloneError):
            efficacy.measure_rule(shallow_dir, CANONICAL_NEEDLE,
                                  CANONICAL_BORN, placebo="Contract")


def test_from_scars_also_refuses_a_shallow_clone(tmp_path):
    build_fixture_repo(tmp_path)
    source_url = tmp_path.as_uri()
    with tempfile.TemporaryDirectory() as shallow_dir:
        subprocess.run(["git", "clone", "-q", "--depth", "1", source_url,
                        shallow_dir], check=True, capture_output=True)
        with pytest.raises(efficacy.PartialCloneError):
            efficacy.from_scars(shallow_dir)


# ---------------------------------------------------------------------------
# Fixture-exact: raw counts, windows, normalized ratios (module docstring).
# ---------------------------------------------------------------------------

def test_measure_rule_raw_counts_and_windows_exact(tmp_path):
    exp = build_fixture_repo(tmp_path)
    claude_md = (tmp_path / "CLAUDE.md").read_text()
    r = efficacy.measure_rule(str(tmp_path), CANONICAL_NEEDLE, CANONICAL_BORN,
                              rule_file_text=claude_md)

    assert r["schema"] == "campanile-efficacy/v1"
    assert r["epoch"] == "efficacy_v1_needle"
    assert r["needle"] == CANONICAL_NEEDLE
    assert r["pin"] == exp["head"]
    assert r["pin_date"] == "2025-01-10"

    rule = r["rule"]
    assert rule["first_event_date"] == "2024-02-25"
    assert rule["raw_pre"]["events"] == exp["needle_events_pre"] == 2
    assert rule["raw_post"]["events"] == exp["needle_events_post"] == 1
    assert rule["raw_pre"]["window_days"] == pytest.approx(19.0)
    assert rule["raw_post"]["window_days"] == pytest.approx(301.75)
    assert rule["raw_pre"]["total_commits"] == 3
    assert rule["raw_post"]["total_commits"] == 5


def test_measure_rule_normalized_ratios_exact(tmp_path):
    exp = build_fixture_repo(tmp_path)
    claude_md = (tmp_path / "CLAUDE.md").read_text()
    r = efficacy.measure_rule(str(tmp_path), CANONICAL_NEEDLE, CANONICAL_BORN,
                              rule_file_text=claude_md)
    rule = r["rule"]
    assert rule["normalized_pre"] == pytest.approx(2 / 3)
    assert rule["normalized_post"] == pytest.approx(1 / 5)
    # hand check: 30d-scaled raw rates divided by each other collapse the
    # time unit exactly back to the plain event/total proportion —
    # confirms the "per 30d" framing and the plain-ratio implementation
    # agree, not just that each was computed independently correctly.
    raw_ratio_pre = (rule["raw_pre"]["events"] / rule["raw_pre"]["window_days"] * 30) / \
                    (rule["raw_pre"]["total_commits"] / rule["raw_pre"]["window_days"] * 30)
    assert raw_ratio_pre == pytest.approx(rule["normalized_pre"])


def test_measure_rule_actor_split_v1_and_v2(tmp_path):
    """Computation bases (--json only, no prose constant exists for
    this): app_py_born + app_py_pre2 (pre) are both alice (v1 "neither",
    not delegated). app_py_post1 (post) is claude-code[bot] (v1
    "generative", v2 delegated=True — bot-authored, no trailer needed)."""
    build_fixture_repo(tmp_path)
    claude_md = (tmp_path / "CLAUDE.md").read_text()
    r = efficacy.measure_rule(str(tmp_path), CANONICAL_NEEDLE, CANONICAL_BORN,
                              rule_file_text=claude_md)
    rule = r["rule"]
    assert rule["raw_pre"]["actors"] == {"v1": {"neither": 2}, "v2_delegated": 0,
                                         "v2_total": 2}
    assert rule["raw_post"]["actors"] == {"v1": {"generative": 1}, "v2_delegated": 1,
                                          "v2_total": 1}


def test_default_placebo_is_contract_and_deterministic(tmp_path):
    build_fixture_repo(tmp_path)
    claude_md = (tmp_path / "CLAUDE.md").read_text()
    r1 = efficacy.measure_rule(str(tmp_path), CANONICAL_NEEDLE, CANONICAL_BORN,
                               rule_file_text=claude_md)
    r2 = efficacy.measure_rule(str(tmp_path), CANONICAL_NEEDLE, CANONICAL_BORN,
                               rule_file_text=claude_md)
    assert r1["placebo"] == r2["placebo"] == "Contract"


def test_explicit_placebo_overrides_the_default(tmp_path):
    build_fixture_repo(tmp_path)
    r = efficacy.measure_rule(str(tmp_path), CANONICAL_NEEDLE, CANONICAL_BORN,
                              placebo="helpful")
    assert r["placebo"] == "helpful"


# ---------------------------------------------------------------------------
# derive_placebo — direct unit tests (determinism, tie-break, exclusion).
# ---------------------------------------------------------------------------

def test_derive_placebo_ties_broken_by_first_appearance():
    text = "zzzzzz appears once. yyyyyy appears once. zzzzzz second time no -- xxxxxx"
    # "zzzzzz"(2), "appears"(7,x2), "once"(4,too short), "yyyyyy"(1),
    # "second"(6,1), "time"(4,too short), "xxxxxx"(1)
    # highest count: "zzzzzz"=2 and "appears"=2 tie; "zzzzzz" appears
    # first in the text (index 0) so it wins.
    assert efficacy.derive_placebo(text, "needlenotpresent") == "zzzzzz"


def test_derive_placebo_excludes_needle_and_its_substrings():
    text = "UNSAFE_CALL appears here and only here, six six six"
    # "UNSAFE_CALL" is a substring of the needle "UNSAFE_CALL(" -> excluded.
    # "appears"(7) count=1 is the only remaining candidate >= 6 chars.
    assert efficacy.derive_placebo(text, "UNSAFE_CALL(") == "appears"


def test_derive_placebo_returns_none_when_nothing_eligible():
    assert efficacy.derive_placebo("a b c UNSAFE_CALL", "UNSAFE_CALL(") is None


def test_derive_placebo_deterministic_across_calls():
    text = ("The quick brown fox jumps over the lazy dog repeatedly, "
           "repeatedly, and once more repeatedly for good measure.")
    results = {efficacy.derive_placebo(text, "zzz") for _ in range(5)}
    assert len(results) == 1


# ---------------------------------------------------------------------------
# --from-scars: extract_needle + the contract-only-commit contamination
# guard, verified to reproduce the CANONICAL needle's exact counts.
# ---------------------------------------------------------------------------

def test_extract_needle_prefers_backticks_over_bare_words():
    assert efficacy.extract_needle("never call `real_needle` directly") == "real_needle"


def test_extract_needle_falls_back_to_longest_bare_token_excluding_prohib():
    """"never call UNSAFE_CALL directly": candidates >= 6 chars are
    "UNSAFE_CALL"(11) and "directly"(8); "never" is too short to compete
    anyway, but is also excluded via scars.PROHIB regardless. Longest
    wins: UNSAFE_CALL."""
    assert efficacy.extract_needle("never call UNSAFE_CALL directly") == "UNSAFE_CALL"


def test_extract_needle_none_for_purely_short_or_marker_only_text():
    """"this is forbidden": every word is < 6 chars ("this","is") except
    "forbidden"(9), which scars.PROHIB matches (fullmatch) and is
    therefore excluded as a marker word, not a subject -- leaving no
    candidate at all."""
    assert efficacy.extract_needle("this is forbidden") is None


def test_from_scars_extracted_needle_matches_fixture_rule():
    exp = build_fixture_repo
    with tempfile.TemporaryDirectory() as d:
        root = Path(d)
        exp(root)
        result = efficacy.from_scars(str(root))
        assert result["n_evaluated"] == 1
        assert result["n_skipped"] == 0
        ev = result["evaluated"][0]
        assert ev["needle"] == "UNSAFE_CALL"
        assert ev["path"] == "CLAUDE.md"


def test_from_scars_contract_only_commit_exclusion_reproduces_canonical_counts(tmp_path):
    """THE key --from-scars proof: the auto-extracted bare needle
    "UNSAFE_CALL" would, WITHOUT the contract-only-commit exclusion,
    also match rule_birth itself (CLAUDE.md's own prose contains the
    substring "UNSAFE_CALL") -- landing it in the POST bucket (rule_birth
    is exactly at the birth boundary, t >= birth), giving raw pre=2/
    post=2, NOT matching the canonical needle's pre=2/post=1. WITH the
    exclusion (rule_birth touches ONLY CLAUDE.md, its own contract file,
    so it is dropped), the auto-derived needle reproduces the canonical
    needle's exact counts -- verified here directly, not assumed from
    the module docstring's own claim."""
    build_fixture_repo(tmp_path)
    result = efficacy.from_scars(str(tmp_path))
    ev = result["evaluated"][0]
    assert ev["rule"]["raw_pre"]["events"] == 2
    assert ev["rule"]["raw_post"]["events"] == 1   # would be 2 unfiltered
    assert ev["rule"]["normalized_pre"] == pytest.approx(2 / 3)
    assert ev["rule"]["normalized_post"] == pytest.approx(1 / 5)


def test_from_scars_skips_a_rule_with_no_extractable_literal(tmp_path):
    """A purely semantic-shaped rule ("never do this at all" — every
    word under 6 chars) has no >= 6-char token at all -- from_scars must
    skip it (counted, not silently dropped), never crash. Uses "never"
    (not "always"/"forbidden") specifically so scars.PROHIB (the
    EXISTING, narrower census regex: never/do not/don't/must not/
    forbidden -- D7's broader directive gate is WS-R2.4's, not built
    yet) actually detects this as a born rule in the first place."""
    import os
    subprocess.run(["git", "-c", "init.defaultBranch=main", "init", "-q",
                    str(tmp_path)], check=True, capture_output=True)

    def commit(msg, when):
        env = {**os.environ, "GIT_AUTHOR_NAME": "alice",
               "GIT_AUTHOR_EMAIL": "alice@x", "GIT_AUTHOR_DATE": when,
               "GIT_COMMITTER_NAME": "alice", "GIT_COMMITTER_EMAIL": "alice@x",
               "GIT_COMMITTER_DATE": when}
        subprocess.run(["git", "-C", str(tmp_path), "add", "-A"], check=True,
                       capture_output=True)
        subprocess.run(["git", "-C", str(tmp_path), "commit", "-q", "-m", msg],
                       check=True, capture_output=True, env=env)

    (tmp_path / "CLAUDE.md").write_text("# Contract\n")
    commit("c0", "2024-01-01T00:00:00Z")
    with (tmp_path / "CLAUDE.md").open("a") as fh:
        fh.write("- never do this at all\n")
    commit("c1", "2024-01-02T00:00:00Z")

    result = efficacy.from_scars(str(tmp_path))
    assert result["n_evaluated"] == 0
    assert result["n_skipped"] == 1
    assert result["skipped"][0]["reason"] == "no_literal"
    assert result["skipped"][0]["path"] == "CLAUDE.md"


# ---------------------------------------------------------------------------
# Renderer: D11's law (raw pre/post NEVER render), required constants
# present, fence-clean, deterministic.
# ---------------------------------------------------------------------------

def test_render_efficacy_report_never_prints_raw_pre_post(tmp_path):
    """D11: "naive pre/post without normalization NEVER renders." The raw
    counts (2, 1) and the raw per-30d rates are real, distinct-looking
    numbers from the normalized ratios (0.67, 0.20) -- if the renderer
    accidentally used raw_pre/raw_post instead of normalized_pre/post,
    this test would catch it by checking the SPECIFIC raw rate string
    never appears, not just eyeballing the output."""
    build_fixture_repo(tmp_path)
    claude_md = (tmp_path / "CLAUDE.md").read_text()
    r = efficacy.measure_rule(str(tmp_path), CANONICAL_NEEDLE, CANONICAL_BORN,
                              rule_file_text=claude_md)
    report = L.render_efficacy_report(r, repo_name="fx", version="1.1.0")
    assert "0.67" in report and "0.20" in report      # the normalized ratios
    # the raw per-30d rates, rounded to 2dp, must not appear as such
    raw_pre_rate_2dp = f"{r['rule']['raw_pre']['rate_per_30d']:.2f}"
    raw_post_rate_2dp = f"{r['rule']['raw_post']['rate_per_30d']:.2f}"
    assert raw_pre_rate_2dp not in report
    assert raw_post_rate_2dp not in report


def test_render_efficacy_report_contains_required_constants_and_fence_clean(tmp_path):
    build_fixture_repo(tmp_path)
    claude_md = (tmp_path / "CLAUDE.md").read_text()
    r = efficacy.measure_rule(str(tmp_path), CANONICAL_NEEDLE, CANONICAL_BORN,
                              rule_file_text=claude_md)
    report = L.render_efficacy_report(r, repo_name="fx", version="1.1.0")
    assert L.EFF_HEADER in report
    assert L.EFF_NOTE in report
    assert "identity epoch: efficacy_v1_needle" in report
    assert scan_bytes(report.encode()) == []


def test_render_efficacy_report_deterministic():
    computed = {
        "needle": "X", "placebo": "Y", "born": "2024-01-01",
        "pin": "f" * 40, "epoch": "efficacy_v1_needle",
        "rule": {"normalized_pre": 0.5, "normalized_post": 0.25},
        "placebo_measure": {"normalized_pre": None, "normalized_post": 0.1},
    }
    a = L.render_efficacy_report(computed, repo_name="x", version="1.1.0")
    b = L.render_efficacy_report(computed, repo_name="x", version="1.1.0")
    assert a == b
    assert "—" in a   # the None normalized_pre renders as the existing "—" convention


# ---------------------------------------------------------------------------
# CLI: --json / prose, fence, determinism, error paths.
# ---------------------------------------------------------------------------

def _run_cli(*args, cwd):
    return subprocess.run([sys.executable, "-m", "campanile", *args],
                          capture_output=True, text=True, cwd=cwd)


def test_cli_efficacy_json_matches_measure_rule_exactly(tmp_path):
    build_fixture_repo(tmp_path)
    direct = efficacy.measure_rule(str(tmp_path), CANONICAL_NEEDLE, CANONICAL_BORN,
                                   rule_file_text=(tmp_path / "CLAUDE.md").read_text())
    r = _run_cli("efficacy", str(tmp_path), "--rule", CANONICAL_NEEDLE,
                "--born", CANONICAL_BORN, "--json", cwd=ROOT)
    assert r.returncode == 0, r.stderr
    got = json.loads(r.stdout)
    assert got == direct


def test_cli_efficacy_human_readable_prints_prose_and_fence_passes(tmp_path):
    build_fixture_repo(tmp_path)
    r = _run_cli("efficacy", str(tmp_path), "--rule", CANONICAL_NEEDLE,
                "--born", CANONICAL_BORN, cwd=ROOT)
    assert r.returncode == 0, r.stderr
    assert "rule efficacy" in r.stdout
    with pytest.raises(json.JSONDecodeError):
        json.loads(r.stdout)


def test_cli_efficacy_deterministic_across_two_subprocess_runs(tmp_path):
    build_fixture_repo(tmp_path)
    a = _run_cli("efficacy", str(tmp_path), "--rule", CANONICAL_NEEDLE,
                "--born", CANONICAL_BORN, cwd=ROOT)
    b = _run_cli("efficacy", str(tmp_path), "--rule", CANONICAL_NEEDLE,
                "--born", CANONICAL_BORN, cwd=ROOT)
    assert a.returncode == b.returncode == 0
    assert a.stdout == b.stdout


def test_cli_efficacy_requires_rule_and_born_unless_from_scars(tmp_path):
    build_fixture_repo(tmp_path)
    r = _run_cli("efficacy", str(tmp_path), cwd=ROOT)
    assert r.returncode == 2
    assert "--rule" in r.stderr


def test_cli_efficacy_explicit_placebo_skips_rules_file_read(tmp_path):
    """--placebo means --rules-file is never consulted -- passing a
    --rules-file that does not exist must NOT error when --placebo is
    also given."""
    build_fixture_repo(tmp_path)
    r = _run_cli("efficacy", str(tmp_path), "--rule", CANONICAL_NEEDLE,
                "--born", CANONICAL_BORN, "--placebo", "helpful",
                "--rules-file", "NOPE_DOES_NOT_EXIST.md", cwd=ROOT)
    assert r.returncode == 0, r.stderr


def test_cli_efficacy_missing_rules_file_without_placebo_errors_clearly(tmp_path):
    build_fixture_repo(tmp_path)
    r = _run_cli("efficacy", str(tmp_path), "--rule", CANONICAL_NEEDLE,
                "--born", CANONICAL_BORN, "--rules-file", "NOPE.md", cwd=ROOT)
    assert r.returncode == 2
    assert "NOPE.md" in r.stderr


def test_cli_efficacy_from_scars_json_and_prose(tmp_path):
    build_fixture_repo(tmp_path)
    r = _run_cli("efficacy", str(tmp_path), "--from-scars", "--json", cwd=ROOT)
    assert r.returncode == 0, r.stderr
    got = json.loads(r.stdout)
    assert got["n_evaluated"] == 1
    assert got["schema"] == "campanile-efficacy-from-scars/v1"

    r2 = _run_cli("efficacy", str(tmp_path), "--from-scars", cwd=ROOT)
    assert r2.returncode == 0, r2.stderr
    assert L.EFF_HEADER in r2.stdout
    assert scan_bytes(r2.stdout.encode()) == []


def test_cli_efficacy_refuses_a_shallow_clone_with_clear_message(tmp_path):
    build_fixture_repo(tmp_path)
    source_url = tmp_path.as_uri()
    with tempfile.TemporaryDirectory() as shallow_dir:
        subprocess.run(["git", "clone", "-q", "--depth", "1", source_url,
                        shallow_dir], check=True, capture_output=True)
        r = _run_cli("efficacy", shallow_dir, "--rule", CANONICAL_NEEDLE,
                    "--born", CANONICAL_BORN, "--placebo", "x" * 6, cwd=ROOT)
        assert r.returncode == 2
        assert "shallow" in r.stderr
