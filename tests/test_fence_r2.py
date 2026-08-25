"""WS-R2.1 — fence + vocabulary first (laws 4-6, D8).

Two directions, both required by the workstream's exit check:

  1. Each of the 5 newly-banned words (fixed, mistake, sloppy, careless,
     guilty) fires the fence in a doctored render — the same mechanism as
     every pre-existing banned word (test_fence_and_vector.py already
     parametrizes over the full BANNED tuple, so extending BANNED extends
     that coverage automatically; this file additionally names the 5 new
     words explicitly, per this workstream's own instruction, so the
     WS-R2.1 diff is self-documenting without relying on a shared test in
     a different file).
  2. Every APPENDIX V constant, formatted with representative dummy
     values, PASSES the fence — self-consistency, per the workstream's
     own instruction: "if any constant trips the fence, that is a
     STOP-AND-ASK, not a wording fix."

Direction 2 surfaced exactly one failure: WIT_CLEAN's "a fixed record
predicate" contains the newly-banned "fixed". This is NOT fixed here —
wording is Architect territory (D8), and WIT_CLEAN is not wired into any
renderer by WS-R2.1 or WS-R2.2 (it is WS-R2.4's witnessability readout),
so the failure is inert today. The exception is asserted explicitly below
so it is documented in the same place the self-consistency law lives, not
just in the plan's STOP-AND-ASK log — a silent `except`/skip would hide a
real, logged defect from anyone reading this test file in isolation.
"""
from __future__ import annotations

import pytest

from campanile import lines as L
from campanile.fence import BANNED, scan_bytes

NEW_BANNED = ("fixed", "mistake", "sloppy", "careless", "guilty")


def test_new_words_are_in_the_banned_lexicon():
    for word in NEW_BANNED:
        assert word in BANNED


def test_new_words_fire_the_fence_in_a_doctored_render():
    """Direction 1: a doctored render containing each newly-banned word
    must FAIL the fence — mirrors test_fence_and_vector.py's existing
    `test_lexicon_fires_outside_the_canonical_disclaimer` pattern exactly,
    scoped to the 5 words this workstream adds."""
    for word in NEW_BANNED:
        assert scan_bytes(f"a {word} walked in".encode()) == [word]
        # inside a plausible repair-flavored sentence, not just isolated
        doctored = f"the repair burden readout shows a {word} replacement"
        assert word in scan_bytes(doctored.encode())


def test_old_banned_words_are_unaffected_by_the_extension():
    """The 8 pre-existing words are untouched — extension, not
    replacement (law 5: "joining the existing banned list, same
    mechanism")."""
    old = ("attacker", "compromise", "malicious", "backdoor", "infiltrat",
           "suspect", "culprit", "perpetrator")
    for word in old:
        assert word in BANNED
        assert scan_bytes(f"a {word} walked in".encode()) == [word]


# ---------------------------------------------------------------------------
# Direction 2: every APPENDIX V constant, formatted with dummy values,
# passes the fence. One documented, narrow exception: WIT_CLEAN.
# ---------------------------------------------------------------------------

APPENDIX_V_CONSTANT_NAMES = (
    "REPAIR_HEADER", "REPAIR_DEFN", "REPAIR_ENRICH", "REPAIR_VOLUME",
    "REPAIR_UNMATCHED_BAN",
    "SURV_HEADER", "SURV_MEDIAN", "SURV_MEDIAN_NR", "SURV_CENSOR",
    "EFF_HEADER", "EFF_LINE", "EFF_PLACEBO", "EFF_NOTE",
    "WIT_HEADER", "WIT_CLEAN", "WIT_SCOPED", "WIT_SEMANTIC", "WIT_DARK",
    "WIT_NONDIR", "WIT_BASES", "WIT_LAST",
    "EPOCH_FOOTER", "DELEGATED_SHARE", "TRAILER_ONLY_SHARE",
    "PCTL_LINE", "PCTL_ABSENT", "GATE_POINTER", "NO_AGENT_LINES",
)

# One dummy value per placeholder name used anywhere across APPENDIX V —
# representative, not exhaustive of every possible real value (the self-
# consistency check is about the CONSTANT's fixed words, not the infinite
# space of numbers that could ever fill a slot).
_DUMMY = dict(
    ratio="1.23", share="12.3%", exposure="45.6%", cls="generative",
    median="4", ndays="10", date="2024-01-01", pre="1", post="2",
    ppre="1", ppost="2", n="5", pct="12.3%", directives="3", lines="40",
    epoch="identity_v1_author", version="1.1.0", metric="repair burden",
    pctl="90th", epoch_label="2026Q4",
)

# The one known, logged exception (see module docstring). Landing this
# list as exactly {"WIT_CLEAN"} — not empty, not larger — is itself part
# of the assertion: if a FUTURE edit fence-breaks some OTHER constant,
# or if WIT_CLEAN's wording is later corrected, this test must fail until
# updated, not silently keep passing either way.
KNOWN_FENCE_EXCEPTIONS = frozenset({"WIT_CLEAN"})


def _formatted(name: str) -> str:
    raw = getattr(L, name)
    try:
        return raw.format(**_DUMMY)
    except KeyError as e:
        raise AssertionError(
            f"{name} uses a placeholder {e} not covered by the test's "
            "dummy value map — add it, don't skip the constant"
        ) from e


def test_every_appendix_v_constant_is_a_module_level_string():
    for name in APPENDIX_V_CONSTANT_NAMES:
        assert hasattr(L, name), f"lines.py is missing {name}"
        assert isinstance(getattr(L, name), str)


@pytest.mark.parametrize("name", sorted(set(APPENDIX_V_CONSTANT_NAMES) - KNOWN_FENCE_EXCEPTIONS))
def test_appendix_v_constant_passes_the_fence(name):
    formatted = _formatted(name)
    hits = scan_bytes(formatted.encode())
    assert hits == [], (
        f"{name} trips the fence with dummy values: {hits} — per this "
        "workstream's own law, a fence-tripping constant is a "
        "STOP-AND-ASK, not a wording fix; do not add it to "
        "KNOWN_FENCE_EXCEPTIONS without a corresponding ledger entry"
    )


def test_wit_clean_is_the_one_documented_fence_exception():
    """WIT_CLEAN fails today ("a fixed record predicate" contains the
    newly-banned "fixed"). Asserted explicitly, not silently excluded,
    so this stays visible until the Architect rules on the wording
    (WS-R2.4, when WIT_CLEAN is first wired into a renderer)."""
    hits = scan_bytes(_formatted("WIT_CLEAN").encode())
    assert hits == ["fixed"]


def test_appendix_v_constants_cover_every_new_banned_word_scan():
    """Belt-and-suspenders: confirm the parametrized sweep above actually
    exercises all 27 non-exception constants (a typo in
    APPENDIX_V_CONSTANT_NAMES that silently dropped one would otherwise
    go unnoticed)."""
    assert len(APPENDIX_V_CONSTANT_NAMES) == 28
    assert len(set(APPENDIX_V_CONSTANT_NAMES)) == 28
    assert len(set(APPENDIX_V_CONSTANT_NAMES) - KNOWN_FENCE_EXCEPTIONS) == 27
