"""WS-R1.5 regression tests — the two custody-path KEY defects the blame audit
caught on the 14-clone corpus, fixed in replay.py by the Architect:

Mechanism A: git terminates a `--- `/`+++ ` header path with one trailing tab
when the name contains a space (POSIX diff convention). The parser kept the
tab, filing custody under a corrupted key (found on prisma: 3,059 such lines,
one 166-line file reading as 0 lines after a rename could not find the
corrupted entry).

Mechanism B: deleting an EMPTY file emits a "deleted file mode" header and NO
`--- `/`+++ ` lines at all (the empty blob has nothing to show) — symmetric
with empty-file creation's invisibility. The pop never fired and the stale
`[]` entry survived to HEAD (found on pytorch: 216 stale keys).

Mode-only diffs also arrive path-less but must stay a no-op — guarded here.
"""
import subprocess

from campanile.replay import replay, _path_from_git_line


def _run(cwd, *args, env=None):
    subprocess.run(args, cwd=cwd, check=True, capture_output=True, env=env)


def _git(cwd, *args):
    _run(cwd, "git", "-c", "init.defaultBranch=main", *args)


def _commit(cwd, msg, n):
    import os
    env = dict(os.environ)
    stamp = f"2024-03-{10 + n:02d}T12:00:00 +0000"
    env["GIT_AUTHOR_DATE"] = env["GIT_COMMITTER_DATE"] = stamp
    env["GIT_AUTHOR_NAME"] = env["GIT_COMMITTER_NAME"] = "alice"
    env["GIT_AUTHOR_EMAIL"] = env["GIT_COMMITTER_EMAIL"] = "alice@example.com"
    _run(cwd, "git", "commit", "-q", "-m", msg, env=env)


def _init(tmp_path):
    repo = tmp_path / "repo"
    repo.mkdir()
    _git(repo, "init", "-q")
    _git(repo, "config", "user.name", "alice")
    _git(repo, "config", "user.email", "alice@example.com")
    return repo


def test_space_filename_key_is_clean(tmp_path):
    repo = _init(tmp_path)
    d = repo / "docs"
    d.mkdir()
    f = d / "My File.md"
    f.write_text("one\ntwo\nthree\n")
    _git(repo, "add", "-A")
    _commit(repo, "add spaced file", 0)
    f.write_text("one\nTWO\nthree\n")
    _git(repo, "add", "-A")
    _commit(repo, "edit spaced file", 1)

    state = replay(str(repo), "HEAD", lambda i, c, t, s: None)
    assert "docs/My File.md" in state.text          # clean key, no tab
    assert not any("\t" in p for p in state.text)   # no corrupted keys at all
    assert len(state.text["docs/My File.md"]) == 3
    assert len(state.births["docs/My File.md"]) == 3


def test_space_filename_rename_moves_custody(tmp_path):
    repo = _init(tmp_path)
    f = repo / "A File.md"
    f.write_text("x\ny\n")
    _git(repo, "add", "-A")
    _commit(repo, "add", 0)
    _git(repo, "mv", "A File.md", "B File.md")
    _commit(repo, "rename", 1)

    state = replay(str(repo), "HEAD", lambda i, c, t, s: None)
    assert "B File.md" in state.text and len(state.text["B File.md"]) == 2
    assert "A File.md" not in state.text
    assert state.births["B File.md"] == [0, 0]      # births survive the move


def test_zeroed_then_deleted_file_is_popped(tmp_path):
    repo = _init(tmp_path)
    f = repo / "a.txt"
    f.write_text("one\ntwo\n")
    _git(repo, "add", "-A")
    _commit(repo, "add", 0)
    f.write_text("")                                 # zero it (real hunk)
    _git(repo, "add", "-A")
    _commit(repo, "zero", 1)
    _git(repo, "rm", "-q", "a.txt")                  # empty-file deletion:
    _commit(repo, "delete", 2)                       # no ---/+++ lines emitted

    events = []
    state = replay(str(repo), "HEAD", lambda i, c, t, s: None,
                   on_hunk=events.append)
    assert "a.txt" not in state.text                 # the leak, fixed
    assert "a.txt" not in state.births
    kills = [e for e in events if e["path"] == "a.txt" and e["killed"]]
    assert len(kills) == 1 and kills[0]["killed"] == [0, 0]  # the zeroing hunk


def test_mode_only_change_stays_noop(tmp_path):
    repo = _init(tmp_path)
    f = repo / "tool.sh"
    f.write_text("#!/bin/sh\necho hi\n")
    _git(repo, "add", "-A")
    _commit(repo, "add", 0)
    _git(repo, "update-index", "--chmod=+x", "tool.sh")
    _commit(repo, "chmod only", 1)

    state = replay(str(repo), "HEAD", lambda i, c, t, s: None)
    assert len(state.text["tool.sh"]) == 2           # untouched by mode diff
    assert state.births["tool.sh"] == [0, 0]


def test_path_from_git_line_unit():
    assert _path_from_git_line("a/x b/x") == "x"
    assert _path_from_git_line("a/has space.md b/has space.md") == "has space.md"
    # a path containing " b/" — only the equal split is accepted
    assert _path_from_git_line("a/lib b/x b/lib b/x") == "lib b/x"
    # a rename-shaped line (halves differ) refuses to guess
    assert _path_from_git_line("a/old.txt b/new.txt") is None
    assert _path_from_git_line("weird") is None
