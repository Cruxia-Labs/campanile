"""The two traps D16 requires live beside the fixture, not inside it.

(a) `git log --follow --reverse` on a renamed file returns FEWER commits
    than the correct order (plain `--follow`, reversed in Python) --
    the exact truncation law 1 (campanile-public's BUILDER CONTRACT)
    warns about, made visible on real history instead of taken on faith.
    Verified while building fixture_repo.py: plain `--follow` on
    helpers.py sees all 3 commits in its lineage (born as util.py,
    renamed, edited post-rename); `--follow --reverse` collapses to 1.

(b) A shallow clone of the fixture must self-report as shallow via
    `git rev-parse --is-shallow-repository`, so any instrument that
    checks this before running `-S`/`-G` (law 2) can refuse it. Note:
    `--depth` is silently IGNORED by git for a plain local-path clone
    ("--depth is ignored in local clones; use file:// instead") -- a
    clone that skips the file:// URL form would produce a FULL clone
    and make this check pass by accident on the wrong premise. This
    test uses `Path.as_uri()` to build a proper file:// URL for exactly
    that reason.
"""
from __future__ import annotations

import subprocess
import tempfile
from pathlib import Path

from fixture_repo import build_fixture_repo


def _git(root, *args: str) -> str:
    out = subprocess.run(["git", "-C", str(root), *args],
                         check=True, capture_output=True)
    return out.stdout.decode()


def test_follow_reverse_truncates_versus_python_reversed(tmp_path):
    exp = build_fixture_repo(tmp_path)
    renamed = exp["rename_to"]  # "helpers.py"

    forward = _git(tmp_path, "log", "--follow", "--format=%H", "--", renamed)
    forward_shas = [s for s in forward.split("\n") if s]
    python_reversed = list(reversed(forward_shas))  # the LAW: reverse in Python

    buggy = _git(tmp_path, "log", "--follow", "--reverse", "--format=%H",
                 "--", renamed)
    buggy_shas = [s for s in buggy.split("\n") if s]

    # The full, correct lineage: born (util.py), renamed, post-rename edit.
    assert len(python_reversed) == 3

    # Law 1's claim made visible on real history: `--follow --reverse` is
    # not merely differently ordered, it is actually SHORTER.
    assert len(buggy_shas) < len(python_reversed), (
        f"--follow --reverse returned {len(buggy_shas)} commits, "
        f"python-reversed --follow returned {len(python_reversed)} -- "
        "the truncation trap did not manifest on this fixture. Per D16: "
        "restructure the history (it requires the rename), never weaken "
        "this assertion."
    )
    # Whatever the truncated view kept is still a subset of the truth --
    # this is a truncation, not a fabrication.
    assert set(buggy_shas) <= set(python_reversed)


def test_shallow_clone_self_reports_and_full_clone_does_not(tmp_path):
    build_fixture_repo(tmp_path)
    source_url = tmp_path.as_uri()  # NOT f"file://{tmp_path}" -- see module docstring

    with tempfile.TemporaryDirectory() as shallow_dir:
        subprocess.run(["git", "clone", "-q", "--depth", "1", source_url,
                        shallow_dir], check=True, capture_output=True)
        is_shallow = _git(shallow_dir, "rev-parse",
                          "--is-shallow-repository").strip()
        assert is_shallow == "true", (
            "a --depth 1 clone of the fixture must self-report shallow "
            "so instruments can refuse -S/-G on it per law 2"
        )

    with tempfile.TemporaryDirectory() as full_dir:
        subprocess.run(["git", "clone", "-q", source_url, full_dir],
                       check=True, capture_output=True)
        is_full_shallow = _git(full_dir, "rev-parse",
                               "--is-shallow-repository").strip()
        assert is_full_shallow == "false"
