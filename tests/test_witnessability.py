"""`campanile scars --witnessability` — WS-R2.4, D7. Additive: existing
scars.py outputs (census/births/render/find_contracts) are asserted
byte-identical via the EXISTING test_scars.py suite, unmodified by this
workstream — this file only exercises the new surface.

classify_directive_line() is a pure function (no git needed) — most of
this file tests it directly, hand-classifying each example in a comment
BEFORE asserting, then cross-checking every example against the real
function (never assumed). The D16 fixture's own CLAUDE.md is thin (3
lines, one of them a directive) — exercised separately, exactly as this
workstream's own instruction names it ("hand-classify the fixture
CLAUDE.md's lines"), plus one small purpose-built repo covering CLEAN/
SCOPED/UNWITNESSABLE, which the shared fixture's own CLAUDE.md never
reaches (mirrors WS-R4.3-BUILD's own "small purpose-built repo, not a
fixture_repo.py edit" precedent).
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

import pytest
from fixture_repo import build_fixture_repo

from campanile import lines as L
from campanile import scars
from campanile.fence import scan_bytes

ROOT = Path(__file__).resolve().parents[1]


# ---------------------------------------------------------------------------
# is_directive — the gate. Keyword path, imperative-heuristic path, and
# its two empirically-found refinements (heading guard, clause-lead skip).
# ---------------------------------------------------------------------------

def test_directive_keywords_gate_in():
    for line in ("never call X", "do not call X", "don't call X",
                "you must call X", "you must not call X",
                "always call X", "only call X", "this is forbidden",
                "this is required", "please require X"):
        assert scars.is_directive(line), line


def test_non_directive_examples_gate_out():
    assert not scars.is_directive("# Contract")            # heading
    assert not scars.is_directive("- be helpful")           # "be" too short / stopword
    assert not scars.is_directive("This is just reference material.")
    assert not scars.is_directive("requires a review")      # 3rd-person-singular, not imperative


def test_imperative_verb_heuristic_gates_in_a_bare_command():
    assert scars.is_directive("Run the tests before committing.")
    assert scars.is_directive("use `black` for formatting")


def test_heading_guard_prevents_a_noun_heading_from_gating_in():
    """Empirically found (not designed in from first principles): "#
    Contract" -- "contract" is grammatically also a valid bare verb form
    ("to contract with someone"), so without this guard the heuristic
    would gate it in as if it were a command. A heading WITH a real
    keyword still gates in normally (the keyword regex runs first,
    unaffected by this guard)."""
    assert not scars.is_directive("# Contract")
    assert not scars.is_directive("## Formatting")
    assert scars.is_directive("## Never do this")   # keyword path, unaffected


def test_clause_lead_skip_finds_the_main_clause_verb():
    """Empirically found the same way: "before merging, squash your
    commits" -- checking ONLY the line's first word ("before", correctly
    excluded as a non-verb subordinate-clause opener) would miss the
    imperative main clause entirely. Skipping the recognized leading
    clause and testing what follows the comma catches it."""
    assert scars.is_directive("before merging, squash your commits")
    assert scars.is_directive("after review, always deploy")
    # a leading order-word with NO comma (not a two-clause sentence) is
    # unaffected by the skip (nothing to skip past) and still correctly
    # gates out on its own if nothing else licenses it:
    assert not scars.is_directive("before 2024 this used a different format")


# ---------------------------------------------------------------------------
# classify_directive_line — one class at a time, then the two explicit
# precedence cases: UNWITNESSABLE beats CLEAN, and UNWITNESSABLE beats
# SCOPED (REVERSED by Architect ruling 2026-08-25 — order-shape now wins
# over a literal token; see scars.py's "PRECEDENCE REVERSAL" module
# comment for the full empirical case).
# ---------------------------------------------------------------------------

def test_classify_clean_quoted_backticked_and_path_shaped():
    assert scars.classify_directive_line(
        'never commit `secrets.yaml` to the repo') == scars.CLEAN
    assert scars.classify_directive_line(
        'never write to "config/prod.json" directly') == scars.CLEAN
    assert scars.classify_directive_line(
        "never edit docs/SPEC.md by hand") == scars.CLEAN


def test_classify_clean_requires_the_literal_shape_not_just_length():
    """A bare, unquoted/unbacktick/non-path word of length >= 6 does NOT
    qualify, even though it is code-shaped -- see the module comment in
    scars.py for the full reasoning (the D16 fixture's own designed gap
    between "UNSAFE_CALL" and "UNSAFE_CALL(" is one of the three cited
    reasons)."""
    assert scars.classify_directive_line(
        "never call UNSAFE_CALL directly") == scars.SEMANTIC
    assert scars.classify_directive_line(
        "always use logger for output") == scars.SEMANTIC


def test_classify_scoped_glob_and_directory_markers():
    assert scars.classify_directive_line(
        "only touch files matching *.py") == scars.SCOPED
    assert scars.classify_directive_line(
        "do not add files under docs/legacy/") == scars.SCOPED
    assert scars.classify_directive_line(
        "Config files (*.yaml) must be validated.") == scars.SCOPED


def test_classify_unwitnessable_order_words_no_literal_no_scope():
    assert scars.classify_directive_line(
        "before merging, squash your commits") == scars.UNWITNESSABLE
    assert scars.classify_directive_line(
        "Run the tests before committing.") == scars.UNWITNESSABLE
    assert scars.classify_directive_line(
        "always review once the build finishes") == scars.UNWITNESSABLE


def test_classify_non_directive_gate_failures():
    assert scars.classify_directive_line("# Contract") == scars.NON_DIRECTIVE
    assert scars.classify_directive_line(
        "This is just reference material.") == scars.NON_DIRECTIVE


def test_precedence_unwitnessable_beats_clean():
    """REVERSED by Architect ruling 2026-08-25 (was
    test_precedence_clean_beats_unwitnessable, asserting CLEAN). The
    original ruling ("a literal token makes the -S predicate compilable
    regardless of order words") was shown wrong empirically: it read
    litellm's dark share at 3.1% against a sealed flagship study reading
    46% unwitnessable on the same concept. A line matching BOTH the
    order-words test AND a CLEAN literal is now UNWITNESSABLE — the
    literal names WHAT, order-shape hides WHETHER it was obeyed, and the
    record can't see WHETHER no matter how concretely WHAT is named."""
    line = "before merging, never commit `secrets.yaml` to the repo"
    assert scars.classify_directive_line(line) == scars.UNWITNESSABLE


def test_precedence_unwitnessable_beats_scoped():
    """REVERSED by the same 2026-08-25 ruling (was
    test_precedence_scoped_beats_unwitnessable, asserting SCOPED) — the
    identical reasoning applies to SCOPED, which yields to UNWITNESSABLE
    exactly as CLEAN now does."""
    line = "before merging, do not add files under docs/legacy/"
    assert scars.classify_directive_line(line) == scars.UNWITNESSABLE


def test_precedence_reversal_targeted_cases():
    """The three cases named directly by the 2026-08-25 ruling. Each was
    hand-traced against the real regexes before being asserted here (not
    guessed):

    "always run tests before committing changes" -> UNWITNESSABLE. This
    is the ruling's own motivating example: "always" gates it in as a
    directive, and "before" is an order word, so it is UNWITNESSABLE.
    (It contains no quoted/backticked/path-shaped token either, so this
    line was already UNWITNESSABLE under the OLD precedence too — the
    ruling's point is conceptual, that obedience to it is order-shaped
    even though it is built from concrete, findable words, not that this
    specific line used to read differently under the old code.)

    "never use `eval()` anywhere" -> CLEAN. "never" gates it in; "eval()"
    is a 6-character backticked token, meeting _QUOTED_LITERAL_RE's
    {6,}-char floor; no order word appears anywhere in the line. CLEAN
    under both the old and new precedence — a plain literal case with
    nothing to reverse.

    "when editing docs, keep lines short" -> UNWITNESSABLE. No keyword
    match, but the imperative-verb heuristic's clause-lead skip strips
    the leading "when editing docs, " subordinate clause and finds "keep"
    as the main-clause verb, so the gate passes. "when" is an order word,
    so UNWITNESSABLE wins (and, as with the first case, this line has no
    CLEAN/SCOPED marker to have contested it under the old precedence
    either — the trigger word "when" is what makes it UNWITNESSABLE).
    """
    assert scars.classify_directive_line(
        "always run tests before committing changes") == scars.UNWITNESSABLE
    assert scars.classify_directive_line(
        "never use `eval()` anywhere") == scars.CLEAN
    assert scars.classify_directive_line(
        "when editing docs, keep lines short") == scars.UNWITNESSABLE


# ---------------------------------------------------------------------------
# witnessability() on the D16 fixture's real CLAUDE.md (this workstream's
# own named requirement). CLAUDE.md at HEAD: "# Contract\n- be helpful\n
# - never call UNSAFE_CALL directly\n" -- hand-classified:
#   "# Contract"                        -> NON_DIRECTIVE (heading guard)
#   "- be helpful"                      -> NON_DIRECTIVE ("be": len<3 / stopword)
#   "- never call UNSAFE_CALL directly" -> SEMANTIC-SHAPED (bare word, no
#                                          quote/backtick/path shape)
#
# RE-CHECKED under the 2026-08-25 precedence reversal (UNWITNESSABLE now
# tested BEFORE CLEAN/SCOPED): re-classifying does not change this line's
# class, because it changes only which class wins when a line matches
# MORE THAN ONE marker, and this line matches only one to begin with —
# "never call UNSAFE_CALL directly" contains none of the order words
# r"\b(before|after|first|then|prior|once|when|while|during)\b" (checked
# against the fixture's own literal text, not assumed), so it was never
# eligible for UNWITNESSABLE either before or after the reversal. It
# stays SEMANTIC-SHAPED: the bare-word judgment call (a bare
# "UNSAFE_CALL" doesn't qualify as a CLEAN literal) is untouched by this
# ruling and is re-asserted below exactly as before.
#
# n_lines=3, n_directives=1, CLEAN=0, SCOPED=0, UNWITNESSABLE=0,
# SEMANTIC-SHAPED=1, NON_DIRECTIVE=2 — UNCHANGED after the reversal.
# Cross-checked live against the real function (this file's own test
# above already proves each line's classification in isolation) before
# being asserted as the aggregate here.
# ---------------------------------------------------------------------------

def test_witnessability_fixture_claude_md_exact_counts(tmp_path):
    build_fixture_repo(tmp_path)
    computed = scars.witnessability(str(tmp_path))

    assert computed["schema"] == "campanile-witnessability/v1"
    assert computed["epoch"] == "witnessability_v1"
    assert computed["n_lines"] == 3
    assert computed["n_directives"] == 1
    assert computed["counts"] == {
        "CLEAN": 0, "SCOPED": 0, "SEMANTIC-SHAPED": 1,
        "UNWITNESSABLE": 0, "NON_DIRECTIVE": 2,
    }
    assert computed["shares"]["SEMANTIC-SHAPED"] == pytest.approx(1 / 3)
    assert computed["shares"]["NON_DIRECTIVE"] == pytest.approx(2 / 3)
    assert computed["dark_share"] == pytest.approx(0.0)   # UNWITNESSABLE == 0


def test_witnessability_via_cli_json_matches_direct_call(tmp_path):
    build_fixture_repo(tmp_path)
    direct = scars.witnessability(str(tmp_path))
    out_json = tmp_path / "out.json"
    r = subprocess.run(
        [sys.executable, "-m", "campanile", "scars", str(tmp_path),
         "--witnessability", "--json", str(out_json)],
        capture_output=True, text=True, cwd=ROOT,
    )
    assert r.returncode == 0, r.stderr
    got = json.loads(out_json.read_text())
    assert got == direct


# ---------------------------------------------------------------------------
# A small purpose-built repo (not a fixture_repo.py edit — mirrors
# WS-R4.3-BUILD's own precedent) whose CLAUDE.md deliberately exercises
# EVERY class, including CLEAN/SCOPED/UNWITNESSABLE, which the shared
# D16 fixture's own thin 3-line CLAUDE.md never reaches.
# ---------------------------------------------------------------------------

def _build_rich_contract_repo(root: Path) -> None:
    subprocess.run(["git", "-c", "init.defaultBranch=main", "init", "-q",
                    str(root)], check=True, capture_output=True)
    content = (
        "# Contract\n"                                          # NON_DIRECTIVE
        "This project uses Python.\n"                           # NON_DIRECTIVE
        "never commit `secrets.yaml` to the repo\n"             # CLEAN
        "do not add files under docs/legacy/\n"                 # SCOPED
        "before merging, squash your commits\n"                 # UNWITNESSABLE
        "always use logger for output\n"                        # SEMANTIC-SHAPED
    )
    (root / "CLAUDE.md").write_text(content)
    env = {**os.environ, "GIT_AUTHOR_NAME": "alice", "GIT_AUTHOR_EMAIL": "alice@x",
          "GIT_AUTHOR_DATE": "2024-01-01T00:00:00Z",
          "GIT_COMMITTER_NAME": "alice", "GIT_COMMITTER_EMAIL": "alice@x",
          "GIT_COMMITTER_DATE": "2024-01-01T00:00:00Z"}
    subprocess.run(["git", "-C", str(root), "add", "-A"], check=True,
                   capture_output=True)
    subprocess.run(["git", "-C", str(root), "commit", "-q", "-m", "contract"],
                   check=True, capture_output=True, env=env)


def test_witnessability_rich_contract_exercises_every_class(tmp_path):
    _build_rich_contract_repo(tmp_path)
    computed = scars.witnessability(str(tmp_path))
    assert computed["n_lines"] == 6
    assert computed["n_directives"] == 4
    assert computed["counts"] == {
        "CLEAN": 1, "SCOPED": 1, "SEMANTIC-SHAPED": 1,
        "UNWITNESSABLE": 1, "NON_DIRECTIVE": 2,
    }
    assert computed["dark_share"] == pytest.approx(1 / 6)


# ---------------------------------------------------------------------------
# Renderer: all 5 classes always render, fence-clean, deterministic,
# GATE_POINTER is the last non-footer line (completes WS-R7.3).
# ---------------------------------------------------------------------------

def test_render_witnessability_report_all_classes_present_fence_clean(tmp_path):
    _build_rich_contract_repo(tmp_path)
    computed = scars.witnessability(str(tmp_path))
    report = L.render_witnessability_report(computed, repo_name="fx",
                                            version="1.1.0")
    assert L.WIT_HEADER in report
    for const in (L.WIT_CLEAN, L.WIT_SCOPED, L.WIT_SEMANTIC, L.WIT_DARK,
                 L.WIT_NONDIR):
        # each constant's own literal prefix (before the first "{")
        assert const.split("{")[0] in report
    assert L.WIT_BASES.format(directives=4, lines=6) in report
    assert scan_bytes(report.encode()) == []


def test_render_witnessability_report_gate_pointer_is_last_non_footer_line(tmp_path):
    _build_rich_contract_repo(tmp_path)
    computed = scars.witnessability(str(tmp_path))
    report = L.render_witnessability_report(computed, repo_name="fx",
                                            version="1.1.0")
    body_lines = [ln for ln in report.rstrip("\n").split("\n") if ln]
    assert body_lines[-1].startswith("identity epoch:")   # EPOCH_FOOTER
    assert body_lines[-2] == L.GATE_POINTER               # the line before it


def test_render_witnessability_report_deterministic(tmp_path):
    _build_rich_contract_repo(tmp_path)
    computed = scars.witnessability(str(tmp_path))
    a = L.render_witnessability_report(computed, repo_name="fx", version="1.1.0")
    b = L.render_witnessability_report(computed, repo_name="fx", version="1.1.0")
    assert a == b


def test_render_witnessability_report_zero_count_class_still_renders(tmp_path):
    """Unlike survival's empty-cohort omission: this is a complete
    partition, so a zero-count class is still a real fact, always
    printed (0 (0.0%))."""
    build_fixture_repo(tmp_path)   # D16 fixture: CLEAN=0, SCOPED=0, UNWITNESSABLE=0
    computed = scars.witnessability(str(tmp_path))
    report = L.render_witnessability_report(computed, repo_name="fx",
                                            version="1.1.0")
    assert "CLEAN 0 (0.0%)" in report
    assert "SCOPED 0 (0.0%)" in report
    assert "UNWITNESSABLE 0 (0.0%)" in report


# ---------------------------------------------------------------------------
# CLI: default (birth census) output is completely unaffected by the new
# flag's existence — the flag must be OPTED INTO, never change default
# behavior (additive law).
# ---------------------------------------------------------------------------

def test_cli_scars_default_output_unaffected_by_the_new_flag(tmp_path):
    build_fixture_repo(tmp_path)
    r_before = subprocess.run(
        [sys.executable, "-m", "campanile", "scars", str(tmp_path)],
        capture_output=True, text=True, cwd=ROOT)
    r_witnessability = subprocess.run(
        [sys.executable, "-m", "campanile", "scars", str(tmp_path),
         "--witnessability"],
        capture_output=True, text=True, cwd=ROOT)
    assert r_before.returncode == 0
    assert "witnessability" not in r_before.stdout
    assert r_witnessability.stdout != r_before.stdout
    assert "scar tissue" not in r_witnessability.stdout
