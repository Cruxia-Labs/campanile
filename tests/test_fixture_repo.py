"""Ground-truth cross-check for fixture_repo.py's EXPECTED dict.

fixture_repo.py's numbers are described as HAND-COMPUTED (D16), but a
hand computation that is never checked against the instrument it will
later be asserted against is just a second, unverified guess. This file
is that check for the ONE piece of EXPECTED that an existing, frozen
instrument can already answer today -- final per-file custody -- plus
the needle-event count (mirrored directly from ~/observatory/efficacy.py's
method, campanile/replay.py's own first-parent chain ordering, the v1
identity classification of every fixture author, the delegated-trailer
gap the fixture exists to demonstrate, and determinism itself (two
independent builds must produce byte-identical commit shas).

WS-R1.2 (the birth/death event seam) does not exist yet, so total_births /
total_deaths / cascade_chain_depth cannot be cross-checked against a
running instrument yet -- fixture_repo.py's own inline per-commit ledger
and its internal births-minus-deaths assertion are the only checks on
those numbers today. That is D16's whole point: this fixture is the
ground truth WS-R1.2 will be checked against, not the other way around.
"""
from __future__ import annotations

import subprocess

from fixture_repo import build_fixture_repo

from campanile.agent_identity import classify
from campanile.replay import first_parent_chain, replay


def _git(root, *args: str) -> str:
    out = subprocess.run(["git", "-C", str(root), *args],
                         check=True, capture_output=True)
    return out.stdout.decode()


def _custody_snapshot(root):
    """Final per-file author-name -> line-count, and binary owner, read
    straight off the frozen replay.py instrument."""
    state = replay(str(root), "HEAD", lambda *a: None)
    text = {}
    for path, aids in state.text.items():
        counts: dict[str, int] = {}
        for a in aids:
            name = state.authors[a]
            counts[name] = counts.get(name, 0) + 1
        text[path] = counts
    binary = {path: state.authors[a] for path, a in state.binary.items()}
    return text, binary


def test_custody_matches_replay_py_exactly(tmp_path):
    exp = build_fixture_repo(tmp_path)
    text, binary = _custody_snapshot(tmp_path)
    assert text == exp["custody_text_by_file"]
    assert binary == exp["custody_binary_by_file"]
    assert exp["renamed_away_path"] not in text
    assert exp["renamed_away_path"] not in binary
    assert exp["never_registered_path"] not in text
    assert exp["never_registered_path"] not in binary


def test_births_minus_deaths_matches_final_live_lines(tmp_path):
    exp = build_fixture_repo(tmp_path)
    text, _ = _custody_snapshot(tmp_path)
    live = sum(sum(counts.values()) for counts in text.values())
    assert exp["total_births"] - exp["total_deaths"] == live


def test_first_parent_chain_matches_replay_py(tmp_path):
    exp = build_fixture_repo(tmp_path)
    got = first_parent_chain(str(tmp_path), "HEAD")
    assert got == exp["first_parent_chain"]
    assert exp["side_branch_commit"] not in got


def test_rule_birth_commit_index_lands_on_the_right_sha(tmp_path):
    exp = build_fixture_repo(tmp_path)
    chain = exp["first_parent_chain"]
    idx = exp["rule_birth_commit_index"]
    assert chain[idx] == exp["commit_shas"]["rule_birth"]
    subject = _git(tmp_path, "log", "-1", "--format=%s",
                   chain[idx]).strip()
    assert "rule birth" in subject


def test_cascade_commit_indices_land_on_cascade_py(tmp_path):
    exp = build_fixture_repo(tmp_path)
    chain = exp["first_parent_chain"]
    for idx in exp["cascade_commit_indices"]:
        touched = _git(tmp_path, "show", "--format=", "--name-only",
                       chain[idx]).split()
        assert exp["cascade_file"] in touched
    assert len(exp["cascade_commit_indices"]) == exp["cascade_chain_depth"] + 1


def test_needle_events_pre_post_via_git_dash_s(tmp_path):
    """Mirrors ~/observatory/efficacy.py's events()/split_report() method
    exactly: git log --no-merges -S<needle>, bucketed at the rule-birth
    commit's OWN committer timestamp with post as `t >= birth` (inclusive
    -- the rule-birth commit's own timestamp, were it a needle event
    itself, would land POST; it is deliberately not one here, see
    fixture_repo.py's RULE_LINE comment)."""
    exp = build_fixture_repo(tmp_path)
    out = _git(tmp_path, "log", "--no-merges", "--format=%H|%at", "-S",
               exp["needle"], "--", exp["needle_file"])
    rows = [r.split("|") for r in out.strip().split("\n") if r]
    assert len(rows) == exp["needle_events_pre"] + exp["needle_events_post"]

    birth_sha = exp["commit_shas"]["rule_birth"]
    birth_t = int(_git(tmp_path, "show", "-s", "--format=%at",
                       birth_sha).strip())
    pre = [r for r in rows if int(r[1]) < birth_t]
    post = [r for r in rows if int(r[1]) >= birth_t]
    assert len(pre) == exp["needle_events_pre"]
    assert len(post) == exp["needle_events_post"]
    # the rule-birth commit itself never touches the needle file
    assert birth_sha not in {r[0] for r in rows}


def test_author_v1_classes_match_agent_identity(tmp_path):
    exp = build_fixture_repo(tmp_path)
    for name, email in ((("alice", "alice@example.com")),
                        (("claude-code[bot]",
                          "41898282+claude-code-bot@users.noreply.github.com")),
                        (("carol", "carol@example.com")),
                        (("bob", "bob@example.com"))):
        got = classify(name, email) or "neither"
        assert got == exp["authors_v1_class"][name], (name, got)


def test_delegated_trailer_v1_v2_gap_is_real(tmp_path):
    """The gap WS-R1.4 needs: bob's bare author identity classifies
    neither under v1; the trailer he carries classifies generative on
    its own. Both facts checked directly against agent_identity.classify,
    plus the trailer is genuinely git-trailer-parseable off the real
    commit (not just present as message text)."""
    exp = build_fixture_repo(tmp_path)
    author_name, author_email = exp["delegated_trailer_author"]
    v1 = classify(author_name, author_email) or "neither"
    assert v1 == exp["delegated_trailer_v1_class"] == "neither"

    trailer_value = _git(
        tmp_path, "log", "-1",
        "--format=%(trailers:key=Co-authored-by,valueonly,separator=|)",
        exp["commit_shas"]["delegated_born"]).strip()
    assert trailer_value.startswith("Claude <")
    name, _, rest = trailer_value.partition("<")
    email = rest.rstrip(">\n ")
    v2 = classify(name.strip(), email) or "neither"
    assert v2 == exp["delegated_trailer_v2_class"] == "generative"


def test_fixture_is_deterministic_across_independent_builds(tmp_path_factory):
    """No wall-clock, no unseeded randomness (law 10): two from-scratch
    builds in two different directories must produce byte-identical
    commit shas, in the same order."""
    root_a = tmp_path_factory.mktemp("fixture_a")
    root_b = tmp_path_factory.mktemp("fixture_b")
    exp_a = build_fixture_repo(root_a)
    exp_b = build_fixture_repo(root_b)
    assert exp_a["first_parent_chain"] == exp_b["first_parent_chain"]
    assert exp_a["side_branch_commit"] == exp_b["side_branch_commit"]
    assert exp_a["commit_shas"] == exp_b["commit_shas"]
