"""A synthetic repository exercises the scar census end-to-end.

Three commandments with three distinct birth shapes: born alone (a
contract-only commit), born co-committed (beside a code change), and a
duplicate re-add that must NOT count twice. Plus the law this module
exists to enforce: the walker must read the FULL history — the
`--follow --reverse` truncation trap yields exactly one commit, and the
assertions below fail under it.
"""
from __future__ import annotations

import os
import subprocess
from pathlib import Path

from campanile.scars import births, census, find_contracts, render


def _mk_repo(root: Path) -> None:
    def g(*args, date="2026-01-01T00:00:00Z"):
        env = {**os.environ,
               "GIT_AUTHOR_DATE": date, "GIT_COMMITTER_DATE": date,
               "GIT_AUTHOR_NAME": "a", "GIT_AUTHOR_EMAIL": "a@x",
               "GIT_COMMITTER_NAME": "c", "GIT_COMMITTER_EMAIL": "c@x"}
        subprocess.run(["git", "-C", str(root), *args], check=True,
                       capture_output=True, env=env)

    g("init", "-q", "-b", "main")
    (root / "CLAUDE.md").write_text("# contract\n- be helpful\n")
    g("add", "CLAUDE.md")
    g("commit", "-q", "-m", "c1: contract born, no prohibitions")
    # birth 1: contract-only commit (NOT co-committed)
    (root / "CLAUDE.md").write_text(
        "# contract\n- be helpful\n- never delete the fixtures directory\n")
    g("add", "CLAUDE.md")
    g("commit", "-q", "-m", "c2: rule alone", date="2026-02-01T00:00:00Z")
    # birth 2: rule + code change in one commit (CO-COMMITTED)
    (root / "app.py").write_text("x = 1\n")
    (root / "CLAUDE.md").write_text(
        "# contract\n- be helpful\n- never delete the fixtures directory\n"
        "- do not run the app without the sandbox flag\n")
    g("add", "CLAUDE.md", "app.py")
    g("commit", "-q", "-m", "c3: rule beside code",
      date="2026-03-01T00:00:00Z")
    # c4: duplicate re-add after a removal — must not double-count
    (root / "CLAUDE.md").write_text("# contract\n- be helpful\n")
    g("add", "CLAUDE.md")
    g("commit", "-q", "-m", "c4: rules removed", date="2026-04-01T00:00:00Z")
    (root / "CLAUDE.md").write_text(
        "# contract\n- be helpful\n- never delete the fixtures directory\n")
    g("add", "CLAUDE.md")
    g("commit", "-q", "-m", "c5: rule re-added", date="2026-05-01T00:00:00Z")


def test_scar_census(tmp_path):
    _mk_repo(tmp_path)
    assert find_contracts(str(tmp_path)) == ["CLAUDE.md"]
    b = births(str(tmp_path), "CLAUDE.md")
    # two distinct rules; the re-add deduplicates
    assert len(b) == 2
    by_rule = {x["rule"]: x for x in b}
    solo = by_rule["- never delete the fixtures directory"]
    beside = by_rule["- do not run the app without the sandbox flag"]
    assert solo["co_committed"] is False and solo["date"] == "2026-02-01"
    assert beside["co_committed"] is True and beside["n_other_files"] == 1
    assert beside["date"] == "2026-03-01"
    cen = census(str(tmp_path))
    assert cen["births"] == 2 and cen["co_committed"] == 1
    rep = render("mini", cen, full=True)
    assert "scar tissue: 1/2" in rep
    assert "never a claim about causes or intent" in rep
    # full listing prints both rules with dates
    assert "2026-02-01" in rep and "2026-03-01" in rep


def test_no_contract(tmp_path):
    subprocess.run(["git", "-C", str(tmp_path), "init", "-q", "-b", "main"],
                   check=True, capture_output=True)
    assert census(str(tmp_path)) == {"contracts": [], "births": 0,
                                     "co_committed": 0}
    assert "no agent contract found" in render("empty", census(str(tmp_path)))
