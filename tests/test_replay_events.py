"""The replay event seam — WS-R1.2, D1.

`CustodyState.births` is a parallel array to `state.text`, always
maintained (no flag): every surviving line's first-parent commit INDEX at
which it was born. `on_hunk`, an optional callback to `replay()` /
`replay_from_lines()`, fires once per applied hunk with {"commit_index",
"path", "killed" (a flat list of birth indices, one per killed line),
"born" (count of lines born in this hunk)}. It also fires for a whole-file
deletion and a text->binary transition (killed = every surviving line's
birth index, born=0) -- neither of which the shared D16 fixture happens to
exercise, so those two branches get a small hand-built repo of their own
below, separate from fixture_repo.py.

Every number in the fixture-backed tests is checked against
tests/fixture_repo.py's EXPECTED dict -- the ground truth WS-R1.1 built and
cross-checked against the unmodified replay.py before this seam existed
(see test_fixture_repo.py's docstring). Custody itself (state.text /
state.binary / state.authors) is untouched by this seam; the last
fixture-backed test here re-asserts the full EXPECTED custody dict to prove
it -- the same dict test_fixture_repo.py already pins, now read off a
replay() call that also has on_hunk wired, to prove the observer changes
nothing observable.
"""
from __future__ import annotations

import os
import subprocess
from pathlib import Path

from fixture_repo import ALICE, BOB, BOT, CAROL, build_fixture_repo

from campanile.agent_identity import classify
from campanile.replay import Commit, replay

EMAIL_BY_NAME = {name: email for name, email in (ALICE, BOT, CAROL, BOB)}


def _classify_commit(commit: Commit) -> str:
    email = EMAIL_BY_NAME[commit.author]
    return classify(commit.author, email) or "neither"


def _replay_with_events(root):
    """Run the real replay() exactly as a consumer (survival, repair)
    would: record the index->Commit map from on_commit, and every on_hunk
    event."""
    commits: dict[int, Commit] = {}
    events: list[dict] = []

    def on_commit(index, commit, touched, state):
        commits[index] = commit

    def on_hunk(event):
        events.append(event)

    state = replay(str(root), "HEAD", on_commit, on_hunk)
    return state, commits, events


# ---------------------------------------------------------------------------
# (a) structural invariant: len(births[p]) == len(text[p]) after EVERY commit
# ---------------------------------------------------------------------------

def test_births_len_matches_text_len_after_every_commit(tmp_path):
    build_fixture_repo(tmp_path)
    violations = []

    def on_commit(index, commit, touched, state):
        if set(state.text) != set(state.births):
            violations.append(("keyset", index, set(state.text),
                               set(state.births)))
            return
        for path, lines in state.text.items():
            births = state.births[path]
            if len(births) != len(lines):
                violations.append(("length", index, path, len(lines),
                                   len(births)))

    replay(str(tmp_path), "HEAD", on_commit)
    assert violations == []


# ---------------------------------------------------------------------------
# (b) exact event reconciliation: totals + per-class birth totals
# ---------------------------------------------------------------------------

def test_event_totals_match_fixture_births_and_deaths(tmp_path):
    exp = build_fixture_repo(tmp_path)
    _state, commits, events = _replay_with_events(tmp_path)

    total_born = sum(e["born"] for e in events)
    total_killed = sum(len(e["killed"]) for e in events)
    assert total_born == exp["total_births"] == 22
    assert total_killed == exp["total_deaths"] == 5

    by_class = {"generative": 0, "mechanical": 0, "neither": 0}
    for e in events:
        if e["born"] == 0:
            continue
        by_class[_classify_commit(commits[e["commit_index"]])] += e["born"]
    assert by_class == exp["births_by_class"] == {
        "generative": 5, "mechanical": 0, "neither": 17,
    }


# ---------------------------------------------------------------------------
# (c) death attribution through the rename
# ---------------------------------------------------------------------------

def test_rename_keeps_original_birth_indices(tmp_path):
    exp = build_fixture_repo(tmp_path)
    state, _commits, _events = _replay_with_events(tmp_path)

    assert exp["rename_commit_index"] == 8
    assert exp["rename_post_edit_commit_index"] == 9
    # util.py's original 3 lines were born at commit index 1 (util_born);
    # the rename (index 8) moves them unchanged; the post-rename edit
    # (index 9) appends a 4th line born at index 9.
    assert exp["rename_from"] not in state.text
    assert exp["rename_from"] not in state.births
    assert state.births[exp["rename_to"]] == [1, 1, 1, 9]
    assert len(state.text[exp["rename_to"]]) == 4


# ---------------------------------------------------------------------------
# (d) the merge case: births carry the MERGE commit's index, not the
# side-branch author's commit
# ---------------------------------------------------------------------------

def test_merge_commit_births_carry_the_merge_index(tmp_path):
    exp = build_fixture_repo(tmp_path)
    state, _commits, _events = _replay_with_events(tmp_path)

    merge_idx = exp["merge_commit_index"]
    assert merge_idx == 14
    assert state.births[exp["merge_file"]] == [merge_idx, merge_idx]
    assert len(state.text[exp["merge_file"]]) == 2


# ---------------------------------------------------------------------------
# (e) same-day birth-and-death: the killed event's birth index is exactly
# its killer's predecessor in the fixture's chain
# ---------------------------------------------------------------------------

def test_sameday_death_event_birth_index_is_its_predecessor(tmp_path):
    exp = build_fixture_repo(tmp_path)
    _state, _commits, events = _replay_with_events(tmp_path)

    birth_idx = exp["sameday_birth_commit_index"]
    death_idx = exp["sameday_death_commit_index"]
    assert death_idx == birth_idx + 1

    matches = [e for e in events
              if e["path"] == exp["sameday_file"]
              and e["commit_index"] == death_idx]
    assert len(matches) == 1
    assert matches[0]["killed"] == [birth_idx]
    assert matches[0]["born"] == 0


# ---------------------------------------------------------------------------
# (f) the empty-file physics, pinned for births too: became-empty (case 9)
# gets a real [] in both dicts; brand-new empty (case 7) is in NEITHER
# ---------------------------------------------------------------------------

def test_empty_file_physics_pinned_for_births_too(tmp_path):
    exp = build_fixture_repo(tmp_path)
    state, _commits, _events = _replay_with_events(tmp_path)

    assert state.text[exp["sameday_file"]] == []
    assert state.births[exp["sameday_file"]] == []

    assert exp["empty_file"] not in state.text
    assert exp["empty_file"] not in state.births


# ---------------------------------------------------------------------------
# The whole EXPECTED custody dict, re-derived with on_hunk wired: proves the
# observer seam changes nothing observable about custody itself.
# ---------------------------------------------------------------------------

def test_custody_unchanged_by_the_seam(tmp_path):
    exp = build_fixture_repo(tmp_path)
    state, _commits, _events = _replay_with_events(tmp_path)

    text = {}
    for path, aids in state.text.items():
        counts: dict[str, int] = {}
        for a in aids:
            name = state.authors[a]
            counts[name] = counts.get(name, 0) + 1
        text[path] = counts
    binary = {path: state.authors[a] for path, a in state.binary.items()}

    assert text == exp["custody_text_by_file"]
    assert binary == exp["custody_binary_by_file"]
    assert exp["renamed_away_path"] not in text
    assert exp["renamed_away_path"] not in binary
    assert exp["never_registered_path"] not in text
    assert exp["never_registered_path"] not in binary


# ---------------------------------------------------------------------------
# Supplementary (beyond the required a-f list): the two special-case
# on_hunk fires D1 names explicitly -- whole-file deletion and a
# text->binary transition -- which the shared D16 fixture never exercises.
# A minimal, throwaway repo; fixture_repo.py is untouched.
# ---------------------------------------------------------------------------

def _commit(root: Path, who: tuple[str, str], date: str, message: str) -> None:
    name, email = who
    env = {**os.environ,
          "GIT_AUTHOR_NAME": name, "GIT_AUTHOR_EMAIL": email,
          "GIT_AUTHOR_DATE": date,
          "GIT_COMMITTER_NAME": name, "GIT_COMMITTER_EMAIL": email,
          "GIT_COMMITTER_DATE": date}
    subprocess.run(["git", "-C", str(root), "add", "-A"],
                   check=True, capture_output=True)
    subprocess.run(["git", "-C", str(root), "commit", "-q", "-m", message],
                   check=True, capture_output=True, env=env)


def test_special_case_events_deletion_and_text_to_binary(tmp_path):
    who = ("dana", "dana@example.com")
    subprocess.run(["git", "-c", "init.defaultBranch=main", "init", "-q",
                    str(tmp_path)], check=True, capture_output=True)

    (tmp_path / "doomed.txt").write_text("one\ntwo\n")
    _commit(tmp_path, who, "2024-06-01T00:00:00Z", "doomed.txt born")        # index 0

    (tmp_path / "doomed.txt").unlink()
    _commit(tmp_path, who, "2024-06-02T00:00:00Z", "doomed.txt deleted")    # index 1

    (tmp_path / "shifty.txt").write_text("alpha\n")
    _commit(tmp_path, who, "2024-06-03T00:00:00Z", "shifty.txt born text")  # index 2

    (tmp_path / "shifty.txt").write_bytes(b"\x00\x01binary-now")
    _commit(tmp_path, who, "2024-06-04T00:00:00Z", "shifty.txt turns binary")  # index 3

    events: list[dict] = []
    state = replay(str(tmp_path), "HEAD", lambda *a: None, events.append)

    # doomed.txt: one birth event (index 0, 2 lines) + one whole-file
    # deletion event (index 1) -- filter to the deletion specifically.
    doomed = [e for e in events if e["path"] == "doomed.txt"]
    assert len(doomed) == 2
    deletion = [e for e in doomed if e["commit_index"] == 1]
    assert len(deletion) == 1
    assert deletion[0]["killed"] == [0, 0]  # both lines born at index 0
    assert deletion[0]["born"] == 0
    assert "doomed.txt" not in state.text
    assert "doomed.txt" not in state.births

    # shifty.txt: one birth event (index 2, 1 line) + one text->binary
    # transition event (index 3) -- filter to the transition specifically.
    shifty = [e for e in events if e["path"] == "shifty.txt"]
    assert len(shifty) == 2
    to_binary = [e for e in shifty if e["commit_index"] == 3]
    assert len(to_binary) == 1
    assert to_binary[0]["killed"] == [2]  # the one line born at index 2
    assert to_binary[0]["born"] == 0
    assert "shifty.txt" not in state.text
    assert "shifty.txt" not in state.births
    assert state.binary["shifty.txt"] == state.author_id(who[0])
