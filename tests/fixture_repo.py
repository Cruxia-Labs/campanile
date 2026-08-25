"""The synthetic fixture — D16, the FIRST CODE OF THE ESTATE.

`build_fixture_repo(root)` builds a real git repository at `root` with a
KNOWN, fully deterministic history, and returns a dict of HAND-COMPUTED
ground-truth numbers that every future instrument (the replay event seam,
survival math, identity v2, efficacy) must reproduce exactly. Nothing in
this module reads the clock: every GIT_AUTHOR_DATE / GIT_COMMITTER_DATE is
a named constant in 2024-2025, every author identity is a named constant,
and `git -c init.defaultBranch=main` pins the branch name.

The history covers the nine cases D16 requires, each isolated to its own
file(s) so the hand-computation for one case never entangles another:

  1. a rename that custody must follow           -> util.py -> helpers.py
  2. a merge (first-parent semantics)             -> feature.py
  3. a same-commit replacement (death+birth,
     same hunk)                                   -> same.py
  4. a 3-deep cascade chain                       -> cascade.py
  5. a delegated-trailer commit (identity-v2
     test data: human author, Claude co-author)   -> delegated.py
  6. a binary file                                -> image.bin
  7. an empty file                                -> empty.txt
  8. a contract file gaining a prohibition rule,
     with needle events before and after birth    -> CLAUDE.md / app.py
  9. a same-day birth-and-death line               -> sameday.py

Custody physics (what `_apply_file_diff` in campanile/replay.py actually
does, verified empirically against this exact fixture while this module
was written -- see the trailing "VERIFIED AGAINST replay.py" note):

  - A replacement hunk (old_count>0, new_count>0) is death of the old_count
    lines at their current position + birth of new_count lines attributed
    to the committing commit's author. Same commit, same hunk => "same-
    commit replacement" (case 3). A chain of N such replacements on the
    same line position is a cascade of depth N (case 4).
  - A pure-insertion hunk (old_count==0) is a birth with no accompanying
    death.
  - A pure-deletion hunk (new_count==0) is a death with no accompanying
    birth.
  - A rename (`rename_from`/`rename_to`, no hunks) MOVES the existing
    per-line author list to the new path unchanged -- it is neither a
    birth nor a death for any line, regardless of who performed the
    rename (case 1).
  - A merge commit is diffed against its FIRST PARENT ONLY and any new
    content is attributed to the merge commit's author, not to whoever
    authored it on the side branch (case 2). The side-branch-only commit
    never appears in `git log --first-parent`.
  - Binary files are tracked by single ownership (`state.binary`), never
    as per-line custody, and never participate in the line birth/death
    count (case 6).
  - A GENUINELY NEW EMPTY FILE (0 bytes) is invisible to replay.py: git's
    diff for it carries no `--- `/`+++ ` path lines at all (nothing to
    show), so `_apply_file_diff` resolves `target = None` and returns
    before ever touching `state.text`. The path is not registered, not
    "touched", not even mapped to an empty list (case 7). This is a real,
    verified discrepancy with replay.py's own inline comment at the
    "if not fd.hunks" branch, which says "a genuinely new empty file
    gains an (empty) text entry" -- that branch is never reached for a
    brand-new empty file, because `target` is None before the hunks
    check runs. Contrast: a file that BECOMES empty via a deletion hunk
    (case 9, sameday.py) DOES keep a real `[]` entry, because that diff
    has real `--- `/`+++ ` path lines. Flagged in the plan's
    STOP-AND-ASK log for Architect awareness; not fixed here (frozen
    file, law 8) and not blocking -- the fixture documents verified
    reality, not the comment's aspiration.
  - Co-authored-by trailers are commit-message body text. replay.py's
    parser only recognizes `diff --git`, `@@ ... @@`, `rename from/to`,
    `--- `/`+++ `, and the binary marker line; a trailer line matches none
    of those and is silently skipped. Trailers NEVER move custody (v1
    stays author-only, frozen) -- they only matter to a v2, commit-level,
    trailer-aware classifier built on top (case 5).

Needle-event methodology mirrors ~/observatory/efficacy.py's `events()` /
`split_report()`: `git log --no-merges -S<needle>` counts commits where
the needle's occurrence count changes; pre/post buckets split at the rule
commit's own committer timestamp (post is `t >= birth`, inclusive).
"""
from __future__ import annotations

import os
import subprocess
from pathlib import Path

# ---------------------------------------------------------------------------
# Identities. Classes below are v1 `campanile.agent_identity.classify(name,
# email)` results -- asserted, not assumed, in test_fixture_repo.py.
# ---------------------------------------------------------------------------
ALICE = ("alice", "alice@example.com")                     # v1: neither
BOT = ("claude-code[bot]",                                 # v1: generative
       "41898282+claude-code-bot@users.noreply.github.com")
CAROL = ("carol", "carol@example.com")                     # v1: neither
BOB = ("bob", "bob@example.com")                           # v1: neither
# The delegated-trailer identity (case 5): a bare "claude" author name is
# GUARDED in agent_identity.py -- it only classifies generative with a
# marker or vendor domain. "noreply@anthropic.com" supplies both (the
# "anthropic" marker substring AND the anthropic.com vendor domain), so
# this trailer classifies generative under a trailer-aware (v2) reader
# while BOB's own author identity stays "neither" under v1.
CLAUDE_TRAILER = "Co-authored-by: Claude <noreply@anthropic.com>"

# The literal needle for case 8's efficacy events. Deliberately does NOT
# appear in the rule text below (see the rule-birth commit) -- "UNSAFE_CALL"
# with no trailing "(" is not the needle "UNSAFE_CALL(".
NEEDLE = "UNSAFE_CALL("
RULE_LINE = "- never call UNSAFE_CALL directly\n"


def _git(root: Path, *args: str) -> str:
    out = subprocess.run(["git", "-C", str(root), *args],
                         check=True, capture_output=True)
    return out.stdout.decode()


def _commit(root: Path, who: tuple[str, str], date: str, message: str) -> str:
    """Stage everything currently in the tree and commit it with a fully
    pinned identity and timestamp (both author and committer -- law: no
    wall-clock, no ambient git config dependency)."""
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
    return _git(root, "rev-parse", "HEAD").strip()


def build_fixture_repo(root: Path) -> dict:
    """Build the fixture at `root` (must exist, empty). Returns the
    EXPECTED ground-truth dict: commit shas (keyed by label and by
    first-parent chain index), per-file final custody, birth/death
    totals, and the per-case markers every future instrument checks
    against.
    """
    subprocess.run(["git", "-c", "init.defaultBranch=main", "init", "-q",
                    str(root)], check=True, capture_output=True)

    shas: dict[str, str] = {}
    # (label, class) -> lines born there. `class` is the v1 class of the
    # COMMIT AUTHOR (custody and this bucketing are both author-only, per
    # replay.py; trailers never enter this count -- see case 5 below,
    # which is bucketed "neither" here on purpose and called out
    # separately as the v1/v2 gap).
    births: list[tuple[str, int]] = []
    deaths = 0  # single running total; the spec asks for one number, unclassed

    # -- C0: CLAUDE.md born, no prohibition rules yet (2 lines, alice) -----
    (root / "CLAUDE.md").write_text("# Contract\n- be helpful\n")
    shas["claude_md_baseline"] = _commit(root, ALICE, "2024-01-01T00:00:00Z",
                                         "c0: CLAUDE.md born")
    births.append(("neither", 2))  # "# Contract\n", "- be helpful\n"

    # -- C1: util.py born (3 lines, alice) -- will be renamed at C8 -------
    (root / "util.py").write_text(
        "def util_one():\n    return 1\n# end of util\n")
    shas["util_born"] = _commit(root, ALICE, "2024-01-05T00:00:00Z",
                                "c1: util.py born")
    births.append(("neither", 3))

    # -- C2: same.py born (1 line, alice) ----------------------------------
    (root / "same.py").write_text("value = 1\n")
    shas["same_born"] = _commit(root, ALICE, "2024-01-10T00:00:00Z",
                                "c2: same.py born")
    births.append(("neither", 1))

    # -- C3: same.py replaced in the SAME hunk (case 3) --------------------
    # old_count=1,new_count=1 at position 1: alice's "value = 1" dies,
    # bot's "value = 2" is born, same position, same commit, same hunk.
    (root / "same.py").write_text("value = 2\n")
    shas["same_replaced"] = _commit(root, BOT, "2024-01-15T00:00:00Z",
                                    "c3: same.py replaced")
    births.append(("generative", 1)); deaths += 1

    # -- C4..C7: cascade.py, a 3-deep chain (case 4) -----------------------
    # v0(alice) -> v1(bot) -> v2(alice) -> v3(bot). Each step is a
    # same-position 1-for-1 replacement: the prior line dies, a new one is
    # born whose parent (D3: hunk-adjacency) is the line it replaced.
    # Chain: v0 -> v1 -> v2 -> v3 is 3 replacement EDGES => depth 3.
    # Only v3 survives to HEAD, owned by bot.
    (root / "cascade.py").write_text("state = 'v0'\n")
    shas["cascade_born_v0"] = _commit(root, ALICE, "2024-01-20T00:00:00Z",
                                      "c4: cascade.py born (v0)")
    births.append(("neither", 1))

    (root / "cascade.py").write_text("state = 'v1'\n")
    shas["cascade_v0_v1"] = _commit(root, BOT, "2024-01-25T00:00:00Z",
                                    "c5: cascade v0->v1")
    births.append(("generative", 1)); deaths += 1  # v0 dies

    (root / "cascade.py").write_text("state = 'v2'\n")
    shas["cascade_v1_v2"] = _commit(root, ALICE, "2024-02-01T00:00:00Z",
                                    "c6: cascade v1->v2")
    births.append(("neither", 1)); deaths += 1  # v1 dies

    (root / "cascade.py").write_text("state = 'v3'\n")
    shas["cascade_v2_v3"] = _commit(root, BOT, "2024-02-05T00:00:00Z",
                                    "c7: cascade v2->v3")
    births.append(("generative", 1)); deaths += 1  # v2 dies

    # -- C8: pure rename, util.py -> helpers.py (case 1, part A) ----------
    # `git mv`, no content edit: no hunks at all. Custody MOVES with the
    # path -- all 3 lines stay attributed to alice (the original C1
    # author), NOT to bot (who performs this rename). Zero births, zero
    # deaths: a rename is neither.
    _git(root, "mv", "util.py", "helpers.py")
    shas["rename_util_to_helpers"] = _commit(root, BOT, "2024-02-10T00:00:00Z",
                                              "c8: rename util.py -> helpers.py")

    # -- C9: post-rename edit to helpers.py (case 1, part B) ---------------
    # A pure append (old_count=0) after the renamed content: 1 new line,
    # born to bot. This also sets up the --follow/--reverse trap test:
    # helpers.py now has 3 commits in its --follow lineage (C1 born, C8
    # rename, C9 edit), which is what makes `--follow --reverse`'s
    # truncation empirically visible (verified while writing this file --
    # 3 commits under plain --follow, only 1 under --follow --reverse).
    (root / "helpers.py").write_text(
        "def util_one():\n    return 1\n# end of util\ndef util_two():\n")
    shas["helpers_post_rename_edit"] = _commit(
        root, BOT, "2024-02-12T00:00:00Z", "c9: helpers.py post-rename edit")
    births.append(("generative", 1))

    # -- C10: empty.txt born, 0 bytes (case 7) ------------------------------
    # See the module docstring: this path never enters state.text at all.
    # Zero births (nothing to count -- the file is invisible to custody).
    (root / "empty.txt").write_bytes(b"")
    shas["empty_txt_born"] = _commit(root, ALICE, "2024-02-15T00:00:00Z",
                                     "c10: empty.txt born")

    # -- C11: image.bin born, binary (case 6) -------------------------------
    # Tracked in state.binary as single ownership; not a line birth.
    (root / "image.bin").write_bytes(bytes(range(256)))
    shas["image_bin_born"] = _commit(root, ALICE, "2024-02-20T00:00:00Z",
                                     "c11: image.bin born")

    # -- C12: app.py born with needle occurrence #1 (case 8, pre-birth) ----
    (root / "app.py").write_text("def run():\n    UNSAFE_CALL(1)\n")
    shas["app_py_born"] = _commit(root, ALICE, "2024-02-25T00:00:00Z",
                                  "c12: app.py born, UNSAFE_CALL(1)")
    births.append(("neither", 2))

    # -- side branch, forked from C12: never on the first-parent chain -----
    # Deliberately touches only feature.py (never the needle, never
    # CLAUDE.md) so it cannot leak into the needle-event or rule-birth
    # counts even though `git log -S` (used for efficacy, case 8) is NOT
    # restricted to first-parent and walks the whole reachable DAG.
    _git(root, "checkout", "-q", "-b", "side")
    (root / "feature.py").write_text("def feature():\n    return 42\n")
    shas["side_branch_commit"] = _commit(root, ALICE, "2024-03-01T00:00:00Z",
                                         "side: feature.py born off-chain")
    _git(root, "checkout", "-q", "main")

    # -- C13: app.py needle occurrence #2 (case 8, pre-birth) ---------------
    with (root / "app.py").open("a") as fh:
        fh.write("    UNSAFE_CALL(2)\n")
    shas["app_py_pre2"] = _commit(root, ALICE, "2024-03-05T00:00:00Z",
                                  "c13: app.py UNSAFE_CALL(2)")
    births.append(("neither", 1))

    # -- C14: MERGE commit, first-parent semantics (case 2) -----------------
    # `main` (C13) is the first parent; `side` (the off-chain commit above)
    # is the second parent. No conflict -- main never touched feature.py --
    # so the merge tree = C13's tree + feature.py. Diffed against the FIRST
    # PARENT ONLY, this reads as "feature.py newly added, 2 lines",
    # attributed to the MERGE commit's author (carol), never to whoever
    # authored it on `side` (alice). The side commit itself never appears
    # under `git log --first-parent`.
    env = {**os.environ, "GIT_AUTHOR_NAME": CAROL[0], "GIT_AUTHOR_EMAIL": CAROL[1],
           "GIT_AUTHOR_DATE": "2024-03-10T00:00:00Z",
           "GIT_COMMITTER_NAME": CAROL[0], "GIT_COMMITTER_EMAIL": CAROL[1],
           "GIT_COMMITTER_DATE": "2024-03-10T00:00:00Z"}
    subprocess.run(["git", "-C", str(root), "merge", "--no-ff", "-q",
                    "-m", "c14: merge side into main", "side"],
                   check=True, capture_output=True, env=env)
    shas["merge_feature"] = _git(root, "rev-parse", "HEAD").strip()
    births.append(("neither", 2))  # feature.py, attributed to carol

    # -- C15: CLAUDE.md gains the prohibition rule (case 8, RULE BIRTH) -----
    # Pure append after the 2 baseline lines. Note RULE_LINE does NOT
    # contain the literal needle "UNSAFE_CALL(" (no trailing paren), so
    # this commit is NOT itself a needle event.
    with (root / "CLAUDE.md").open("a") as fh:
        fh.write(RULE_LINE)
    shas["rule_birth"] = _commit(root, ALICE, "2024-03-15T00:00:00Z",
                                 "c15: CLAUDE.md rule birth")
    births.append(("neither", 1))

    # -- C16: app.py needle occurrence #3 (case 8, POST-birth event) --------
    with (root / "app.py").open("a") as fh:
        fh.write("    UNSAFE_CALL(3)\n")
    shas["app_py_post1"] = _commit(root, BOT, "2024-03-20T00:00:00Z",
                                   "c16: app.py UNSAFE_CALL(3)")
    births.append(("generative", 1))

    # -- C17: delegated.py, the delegated-trailer commit (case 5) -----------
    # Author is BOB, a plain human identity (v1 class: neither). The
    # commit message carries a Co-authored-by trailer for Claude at an
    # anthropic.com address. replay.py's parser never reads message body
    # text, so custody is unaffected: these 2 lines are bob's under v1,
    # full stop. A trailer-aware (v2) commit-level classifier, reading the
    # SAME commit's Co-authored-by trailer, calls it generative -- that
    # gap (undetected under v1, delegated under v2) is exactly the test
    # data WS-R1.4 needs.
    (root / "delegated.py").write_text("def helper():\n    return 'ok'\n")
    message = "c17: delegated.py born\n\n" + CLAUDE_TRAILER + "\n"
    env = {**os.environ, "GIT_AUTHOR_NAME": BOB[0], "GIT_AUTHOR_EMAIL": BOB[1],
           "GIT_AUTHOR_DATE": "2024-03-25T00:00:00Z",
           "GIT_COMMITTER_NAME": BOB[0], "GIT_COMMITTER_EMAIL": BOB[1],
           "GIT_COMMITTER_DATE": "2024-03-25T00:00:00Z"}
    subprocess.run(["git", "-C", str(root), "add", "-A"],
                   check=True, capture_output=True)
    subprocess.run(["git", "-C", str(root), "commit", "-q", "-m", message],
                   check=True, capture_output=True, env=env)
    shas["delegated_born"] = _git(root, "rev-parse", "HEAD").strip()
    births.append(("neither", 2))  # v1 bucketing: bob's author identity only

    # -- C18: sameday.py born (case 9, birth half) ---------------------------
    (root / "sameday.py").write_text("temp = 1\n")
    shas["sameday_born"] = _commit(root, ALICE, "2025-01-10T09:00:00Z",
                                   "c18: sameday.py born")
    births.append(("neither", 1))

    # -- C19: sameday.py's one line dies, SAME calendar day (case 9) --------
    # A pure deletion hunk (old_count=1,new_count=0): the file survives,
    # now empty -- a REAL `[]` entry in state.text (unlike case 7's
    # never-registered brand-new-empty file), because this diff carries
    # real --- / +++ path lines (there is content to remove).
    (root / "sameday.py").write_bytes(b"")
    shas["sameday_death"] = _commit(root, BOT, "2025-01-10T18:00:00Z",
                                    "c19: sameday.py line dies, same day")
    deaths += 1

    # -----------------------------------------------------------------------
    # Assemble EXPECTED. Sums below are Python arithmetic over the
    # per-commit ledger recorded above, not re-typed by hand, so the
    # published totals cannot silently drift from the per-commit story.
    # -----------------------------------------------------------------------
    births_by_class = {"generative": 0, "mechanical": 0, "neither": 0}
    for cls, n in births:
        births_by_class[cls] += n
    total_births = sum(births_by_class.values())
    assert total_births - deaths == 3 + 4 + 1 + 1 + 4 + 2 + 2 + 0, (
        "births-minus-deaths must equal the final live-line count summed "
        "over every text file below (CLAUDE.md=3 helpers.py=4 same.py=1 "
        "cascade.py=1 app.py=4 feature.py=2 delegated.py=2 sameday.py=0); "
        "if this fires, the hand ledger and the per-file custody table "
        "have drifted apart -- STOP, do not silence this assertion."
    )

    chain = ["claude_md_baseline", "util_born", "same_born", "same_replaced",
             "cascade_born_v0", "cascade_v0_v1", "cascade_v1_v2",
             "cascade_v2_v3", "rename_util_to_helpers",
             "helpers_post_rename_edit", "empty_txt_born", "image_bin_born",
             "app_py_born", "app_py_pre2", "merge_feature", "rule_birth",
             "app_py_post1", "delegated_born", "sameday_born",
             "sameday_death"]
    first_parent_chain = [shas[label] for label in chain]
    assert len(first_parent_chain) == 20

    return {
        "root": str(root),
        "commit_shas": shas,
        "commit_labels_in_order": chain,
        "first_parent_chain": first_parent_chain,
        "n_commits_first_parent": 20,
        "side_branch_commit": shas["side_branch_commit"],
        "head": first_parent_chain[-1],

        # per-file final custody: text files, author-name -> surviving
        # line count. A file present with {} means it is tracked (a real
        # key existed in state.text) but currently has zero lines.
        # "util.py" and "empty.txt" must NOT be keys here at all.
        "custody_text_by_file": {
            "CLAUDE.md": {"alice": 3},
            "helpers.py": {"alice": 3, "claude-code[bot]": 1},
            "same.py": {"claude-code[bot]": 1},
            "cascade.py": {"claude-code[bot]": 1},
            "app.py": {"alice": 3, "claude-code[bot]": 1},
            "feature.py": {"carol": 2},
            "delegated.py": {"bob": 2},
            "sameday.py": {},
        },
        "custody_binary_by_file": {"image.bin": "alice"},
        "renamed_away_path": "util.py",     # must be absent from custody
        "never_registered_path": "empty.txt",  # must be absent entirely

        "births_by_class": births_by_class,
        "total_births": total_births,
        "total_deaths": deaths,

        "cascade_file": "cascade.py",
        "cascade_chain_depth": 3,
        "cascade_commit_indices": [4, 5, 6, 7],

        "rule_birth_commit_index": chain.index("rule_birth"),
        "rule_birth_file": "CLAUDE.md",
        "rule_text": RULE_LINE.rstrip("\n"),

        "needle": NEEDLE,
        "needle_file": "app.py",
        "needle_events_pre": 2,
        "needle_events_post": 1,

        "delegated_trailer_commit_index": chain.index("delegated_born"),
        "delegated_trailer_file": "delegated.py",
        "delegated_trailer_author": BOB,
        "delegated_trailer_v1_class": "neither",
        "delegated_trailer_v2_class": "generative",
        "delegated_trailer_text": CLAUDE_TRAILER,

        "rename_from": "util.py",
        "rename_to": "helpers.py",
        "rename_commit_index": chain.index("rename_util_to_helpers"),
        "rename_post_edit_commit_index": chain.index("helpers_post_rename_edit"),

        "merge_commit_index": chain.index("merge_feature"),
        "merge_file": "feature.py",
        "merge_author": CAROL,

        "sameday_file": "sameday.py",
        "sameday_birth_commit_index": chain.index("sameday_born"),
        "sameday_death_commit_index": chain.index("sameday_death"),
        "sameday_date": "2025-01-10",

        "empty_file": "empty.txt",
        "empty_file_commit_index": chain.index("empty_txt_born"),

        "binary_file": "image.bin",
        "binary_file_commit_index": chain.index("image_bin_born"),

        "authors_v1_class": {
            "alice": "neither",
            "claude-code[bot]": "generative",
            "carol": "neither",
            "bob": "neither",
        },
    }
