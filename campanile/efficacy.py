"""efficacy — a rule's birth as a dated intervention (D11, WS-R2.3).

For a literal needle string with a birth date, counts full-history `git
log -S<needle>` events (law 2: full clones only — checked before any
pickaxe walk, in-code, with a clear refusal message; shallow and
promisor/blob-less partial clones both return SILENT ZEROS under -S/-G,
a wrong answer indistinguishable from a clean one), splits them at the
birth date into pre/post, and reports the two D11-mandatory controls
beside the raw counts:

  (a) activity normalization — each window's needle-event count divided
      by the repo's OWN total commit count in the SAME window (both
      counted the same way: `git log --no-merges`, no path restriction,
      walking every non-merge commit reachable from the ref — not
      first-parent-only; a needle event is by construction a member of
      this same population). Dividing two per-30d rates over the SAME
      window cancels the time unit exactly, so "the normalized ratio" is
      simply needle_events / total_commits in that window — a repo-
      activity-adjusted share, immune to the trap D11 names: repo growth
      alone inflating (or repo slowdown deflating) the raw rate can
      manufacture "the rule failed" or "the rule worked" out of nothing.
  (b) a placebo needle — either the caller's own literal (--placebo) or
      a deterministic default: the rule FILE's single most common token
      of length >= 6 that is not the rule's own needle (derive_placebo
      below). Walked and normalized the identical way, so a reader can
      see what "no effect" looks like on THIS repo's own history.

D11's law: naive (un-normalized) pre/post rates NEVER render in prose —
they exist only as raw_pre/raw_post fields in the returned dict (and
therefore in --json), never in campanile.lines.render_efficacy_report().

Actor split follows D6's dual series exactly, never merged: v1 (author-
identity only, campanile.agent_identity.classify) and v2 (author-or-
trailer, agent_identity_v2.classify_commit), computed per matching
commit from ONE `git log -S` pass (the trailer fields ride the same
format string — the pilot's own proven pattern, archived verbatim at
telescope/observatory_pilot/efficacy.py). Neither series has a prose
line in APPENDIX V's efficacy vocabulary (EFF_HEADER/EFF_LINE/
EFF_PLACEBO/EFF_NOTE have no per-class placeholder) — law 4 (NO ESSAYS)
forbids inventing new rendered vocabulary beyond what the plan
specifies, so the actor split lives in the computation bases (--json)
only, exactly as compute_repair()'s strata/deciles do today for numbers
without their own named constant.

Dates: COMMITTER dates throughout (`%cI`/`%ct`), never author dates —
deliberately DIFFERENT from the archived pilot's `%at` (author date).
This is a logged, non-blocking choice (isolated to this new module, no
protected file, easily correctable): the rest of this codebase's
established convention is committer dates (lineage.py's own docstring:
"Dates come ONLY from replay()'s own Commit.date (law: committer dates
...)"), and the pilot is PILOT-GRADE with disclosed defects, mirrored
here for SHAPE (the events()/split_report() split) not for this one
field choice. For the D16 fixture specifically every commit's author
and committer date are identical (fixture_repo.py pins both to the same
value), so this choice changes no fixture-exact number.

"Now" is never wall-clock (law 10): the post-window's end boundary is
the PIN's own committer date (defaults to HEAD, resolved once via `git
rev-parse`), never `datetime.now()`. A rule can only be measured against
history that has already been recorded — the honest limit of a
retrospective instrument, and the same discipline D19 states for every
epoch-tagged number.
"""
from __future__ import annotations

import re
import subprocess
from datetime import datetime, timezone

from campanile.agent_identity import classify
from campanile.agent_identity_v2 import classify_commit, parse_coauthor
from campanile.replay import GIT_PINS

EPOCH = "efficacy_v1_needle"

_SEP1, _SEP2 = "\x01", "\x02"  # the pilot's own separator convention


class PartialCloneError(RuntimeError):
    """Raised when a pickaxe (-S) walk is attempted on a shallow or
    promisor (blob-less/partial) clone. Both fail SILENT-ZERO under -S/-G
    (BUILDER CONTRACT law 2) — a wrong answer indistinguishable from a
    clean one — so refusing in-code, before any -S walk, is mandatory."""


def require_full_clone(repo: str) -> None:
    """law 2's check, verbatim: `--is-shallow-repository` must print
    `false` AND `remote.origin.promisor` must be empty. Raises
    PartialCloneError with a clear, specific message otherwise."""
    shallow = subprocess.run(
        ["git", *GIT_PINS, "-C", repo, "rev-parse", "--is-shallow-repository"],
        check=True, capture_output=True,
    ).stdout.decode().strip()
    if shallow != "false":
        raise PartialCloneError(
            f"{repo!r} is a shallow clone (--is-shallow-repository="
            f"{shallow!r}) -- full-history -S efficacy events require a "
            "full clone (law 2). A shallow clone returns silent zeros "
            "under -S, not an error -- refusing before that can happen. "
            "Re-clone without --depth, or fetch full history first."
        )
    promisor = subprocess.run(
        ["git", *GIT_PINS, "-C", repo, "config", "remote.origin.promisor"],
        capture_output=True,
    ).stdout.decode().strip()
    if promisor:
        raise PartialCloneError(
            f"{repo!r} has remote.origin.promisor={promisor!r} -- a "
            "promisor (blob-less/partial) clone. full-history -S efficacy "
            "events require a full clone (law 2). A partial clone returns "
            "silent zeros under -S, not an error -- refusing before that "
            "can happen."
        )


# ---------------------------------------------------------------------------
# Placebo derivation (D11b) and --from-scars needle extraction. Two
# DIFFERENT, deliberately differently-scoped mechanisms: the placebo law
# is explicit and loose ("the rule file's single most common non-rule
# token of length >= 6" — no quote/backtick/path qualifier at all), while
# --from-scars must extract a literal from an ENGLISH SENTENCE (scars.py's
# births() returns prose, e.g. "never call UNSAFE_CALL directly", not a
# code literal) with a real, disclosed contamination risk if it fires too
# loosely (see events()'s exclude_paths_only parameter below). Unifying
# them would be a worse fit for either job.
# ---------------------------------------------------------------------------

_TOKEN_RE = re.compile(r"[A-Za-z0-9_./-]{6,}")


def derive_placebo(rule_file_text: str, needle: str) -> str | None:
    """The deterministic default placebo: the rule file's single most
    common token of length >= 6 that is not (and does not contain, and
    is not contained by) the rule's own needle. Ties broken by first
    appearance in the text -- deterministic, seed-free (law 10). Returns
    None if no eligible token exists.

    Substring exclusion (not exact-match only) matters because a needle
    like "UNSAFE_CALL(" never appears byte-for-byte as a bare token (the
    trailing "(" falls outside this tokenizer's charset) -- the token
    "UNSAFE_CALL" it decomposes to must still be excluded, or the
    placebo could trivially collide with the rule's own subject.
    """
    counts: dict[str, int] = {}
    first_seen: dict[str, int] = {}
    for i, m in enumerate(_TOKEN_RE.finditer(rule_file_text)):
        tok = m.group(0)
        if tok == needle or tok in needle or (needle and needle in tok):
            continue
        counts[tok] = counts.get(tok, 0) + 1
        first_seen.setdefault(tok, i)
    if not counts:
        return None
    return max(counts, key=lambda t: (counts[t], -first_seen[t]))


_QUOTED_RES = (re.compile(r"`([^`]{6,})`"), re.compile(r'"([^"]{6,})"'),
              re.compile(r"'([^']{6,})'"))


def extract_needle(rule_text: str) -> str | None:
    """Best-effort literal extraction from a rule's PROSE, for
    --from-scars mode. Prefers a backticked or quoted span (the
    strongest signal a human meant a token literally) -- among all such
    spans, the longest wins, ties broken leftmost. Falls back to the
    longest bare token of length >= 6 (this module's own _TOKEN_RE),
    excluding scars.PROHIB's own marker vocabulary (so "always ..."
    doesn't extract "always" as if it were the rule's subject). Returns
    None if no candidate exists at all -- the rule has no literal core
    and cannot be automatically evaluated (a SEMANTIC-shaped rule, in
    D7's vocabulary).

    Deliberately does NOT require quote/backtick/path shape for the
    fallback tier (unlike D7's CLEAN classifier, WS-R2.4) -- a bare
    ALL_CAPS or snake_case identifier in prose ("never call UNSAFE_CALL
    directly") is still the best available signal when nothing quoted
    exists, and --from-scars's own contamination guard (events()'s
    exclude_paths_only) is what makes using it survivable, not a
    stricter literal-shape test here.
    """
    from campanile.scars import PROHIB
    for qre in _QUOTED_RES:
        spans = qre.findall(rule_text)
        if spans:
            return max(spans, key=len)
    candidates = [m.group(0) for m in _TOKEN_RE.finditer(rule_text)
                 if not PROHIB.fullmatch(m.group(0))]
    if not candidates:
        return None
    return max(candidates, key=len)


# ---------------------------------------------------------------------------
# The full-history walks. Two shapes: needle events (actor-classed) and
# total commit activity (unclassed, the D11a denominator) -- SAME
# population (`git log --no-merges`, no --first-parent, no path
# restriction: every non-merge commit reachable from the ref, matching
# the pilot's own events() exactly except for the date field).
# ---------------------------------------------------------------------------

def _parse_iso(s: str) -> datetime:
    return datetime.fromisoformat(s[:-1] + "+00:00" if s.endswith("Z") else s)


def _touched_files(repo: str, sha: str) -> list[str]:
    out = subprocess.run(
        ["git", *GIT_PINS, "-C", repo, "show", "--name-only", "--format=", sha],
        check=True, capture_output=True,
    ).stdout.decode("utf-8", errors="replace")
    return [f for f in out.splitlines() if f.strip()]


def _events(repo: str, needle: str, *, exclude_paths_only: frozenset[str] = frozenset()
           ) -> list[dict]:
    """Every commit where `needle`'s occurrence count changes, full
    history, --no-merges. exclude_paths_only: if given, a matching
    commit whose ENTIRE touched-file set is a subset of this set is
    dropped (the --from-scars contamination guard: a rule's own birth
    or later edit, touching only its own contract file, would otherwise
    self-match if the auto-extracted needle happens to also appear in
    the rule's own prose -- the frozen reconcile_rules/executor.py
    precedent for exactly this filter: "files = [... if f != row['path']];
    if not files: continue # contract-only commit"). Plain --rule mode
    never passes this (empty frozenset, no filtering) -- the task's own
    spec describes a plain, unfiltered walk there, matching the D16
    fixture's own EXPECTED derivation methodology exactly."""
    fmt = (f"%H{_SEP1}%cI{_SEP1}%an{_SEP1}%ae{_SEP1}"
           f"%(trailers:key=Co-authored-by,valueonly,separator={_SEP2})")
    out = subprocess.run(
        ["git", *GIT_PINS, "-C", repo, "log", "--no-merges", f"--format={fmt}",
         "-S", needle],
        check=True, capture_output=True,
    ).stdout.decode("utf-8", errors="surrogateescape")
    rows = []
    stripped = out.rstrip("\n")
    if not stripped:
        return rows
    for line in stripped.split("\n"):
        sha, date_s, an, ae, trailer_blob = line.split(_SEP1)
        if exclude_paths_only:
            files = set(_touched_files(repo, sha))
            if files and files <= exclude_paths_only:
                continue
        co_authors = [parse_coauthor(t) for t in trailer_blob.split(_SEP2) if t.strip()]
        v1 = classify(an, ae) or "neither"
        v2 = classify_commit(an, ae, co_authors)
        rows.append({"sha": sha, "date": _parse_iso(date_s), "author": an,
                    "email": ae, "v1_class": v1, "v2_delegated": v2["delegated"]})
    return rows


def _total_commits(repo: str) -> list[datetime]:
    out = subprocess.run(
        ["git", *GIT_PINS, "-C", repo, "log", "--no-merges", "--format=%cI"],
        check=True, capture_output=True,
    ).stdout.decode("utf-8", errors="replace")
    stripped = out.rstrip("\n")
    return [_parse_iso(s) for s in stripped.split("\n") if s.strip()]


def _actor_summary(rows: list[dict]) -> dict:
    v1: dict[str, int] = {}
    v2_delegated = 0
    for r in rows:
        v1[r["v1_class"]] = v1.get(r["v1_class"], 0) + 1
        if r["v2_delegated"]:
            v2_delegated += 1
    return {"v1": v1, "v2_delegated": v2_delegated, "v2_total": len(rows)}


def _window(rows: list[dict], all_dates: list[datetime], birth: datetime,
           pin_date: datetime) -> dict:
    """One needle's full raw+normalized computation, D11a+D11b's shared
    machinery (used for both the rule's own needle and the placebo)."""
    dates = [r["date"] for r in rows]
    first = min(dates) if dates else birth
    pre_days = max(1.0, (birth - first).total_seconds() / 86400)
    post_days = max(1.0, (pin_date - birth).total_seconds() / 86400)

    pre = [r for r in rows if r["date"] < birth]
    post = [r for r in rows if r["date"] >= birth]   # inclusive, per D16's own law
    total_pre = sum(1 for d in all_dates if first <= d < birth)
    total_post = sum(1 for d in all_dates if d >= birth)

    def ratio(n_events, n_total):
        return (n_events / n_total) if n_total else None

    return {
        "first_event_date": first.date().isoformat() if dates else None,
        "raw_pre": {"events": len(pre), "window_days": pre_days,
                    "rate_per_30d": len(pre) / pre_days * 30,
                    "total_commits": total_pre,
                    "actors": _actor_summary(pre)},
        "raw_post": {"events": len(post), "window_days": post_days,
                     "rate_per_30d": len(post) / post_days * 30,
                     "total_commits": total_post,
                     "actors": _actor_summary(post)},
        "normalized_pre": ratio(len(pre), total_pre),
        "normalized_post": ratio(len(post), total_post),
    }


def measure_rule(repo: str, needle: str, born: str, *, placebo: str | None = None,
                 rule_file_text: str | None = None, pin: str | None = None,
                 exclude_paths_only: frozenset[str] = frozenset()) -> dict:
    """The full D11 computation for one rule. `born`: an ISO date
    (YYYY-MM-DD or full ISO-8601) -- the rule's birth. `placebo`: an
    explicit literal, else derived from `rule_file_text` (required if
    `placebo` is not given -- derive_placebo needs SOME text to scan).
    `pin`: a committish, defaults to HEAD. `exclude_paths_only`: passed
    through to both the rule's own needle walk and the placebo's (the
    --from-scars contamination guard; empty for plain --rule mode).

    Returns computation bases (schema below) -- render_efficacy_report()
    in campanile.lines turns this into the licensed prose; raw_* fields
    NEVER render there (D11: naive pre/post is --json-only)."""
    require_full_clone(repo)

    if placebo is None:
        if rule_file_text is None:
            raise ValueError(
                "measure_rule needs either an explicit placebo or "
                "rule_file_text to derive the default from (D11b)"
            )
        placebo = derive_placebo(rule_file_text, needle)
        if placebo is None:
            raise ValueError(
                "no eligible placebo token (length >= 6, not the rule's "
                "own needle) exists in the given rule file text -- the "
                "placebo control is mandatory (D11b) and cannot be "
                "satisfied automatically here; pass --placebo explicitly"
            )

    birth = _parse_iso(born if "T" in born else born + "T00:00:00+00:00")
    if birth.tzinfo is None:
        birth = birth.replace(tzinfo=timezone.utc)

    pin_ref = pin or "HEAD"
    pin_sha = subprocess.run(
        ["git", *GIT_PINS, "-C", repo, "rev-parse", pin_ref],
        check=True, capture_output=True,
    ).stdout.decode().strip()
    pin_date_s = subprocess.run(
        ["git", *GIT_PINS, "-C", repo, "log", "-1", "--format=%cI", pin_sha],
        check=True, capture_output=True,
    ).stdout.decode().strip()
    pin_date = _parse_iso(pin_date_s)

    all_dates = _total_commits(repo)

    rule_rows = _events(repo, needle, exclude_paths_only=exclude_paths_only)
    rule_window = _window(rule_rows, all_dates, birth, pin_date)

    placebo_rows = _events(repo, placebo, exclude_paths_only=exclude_paths_only)
    placebo_window = _window(placebo_rows, all_dates, birth, pin_date)

    return {
        "schema": "campanile-efficacy/v1",
        "epoch": EPOCH,
        "needle": needle,
        "placebo": placebo,
        "born": born,
        "pin": pin_sha,
        "pin_date": pin_date.date().isoformat(),
        "rule": rule_window,
        "placebo_measure": placebo_window,
    }


# ---------------------------------------------------------------------------
# --from-scars: run scars.py's own birth-dating over every contract file
# in the repo and evaluate every dated prohibition automatically.
# ---------------------------------------------------------------------------

def from_scars(repo: str) -> dict:
    """scars.py's birth machinery, reused (not reimplemented): find every
    contract file, run births() on each, and measure_rule() every dated
    prohibition whose text yields an extract_needle() literal. A rule
    with no extractable literal is SKIPPED, counted, and reported --
    "evaluate EVERY dated prohibition automatically" means best-effort
    over every rule, not that every rule can be automatically measured
    (a SEMANTIC-shaped prohibition, D7's own vocabulary, has no literal
    core -- that is a fact about the rule, not a gap in this function)."""
    from campanile.scars import births, find_contracts

    require_full_clone(repo)

    evaluated = []
    skipped = []
    for path in find_contracts(repo):
        full_text = subprocess.run(
            ["git", *GIT_PINS, "-C", repo, "show", f"HEAD:{path}"],
            capture_output=True,
        ).stdout.decode("utf-8", errors="replace")
        for row in births(repo, path):
            needle = extract_needle(row["rule"])
            if needle is None:
                skipped.append({"path": path, "rule": row["rule"],
                                "date": row["date"], "reason": "no_literal"})
                continue
            measured = measure_rule(
                repo, needle, row["date"], rule_file_text=full_text,
                exclude_paths_only=frozenset({path}),
            )
            evaluated.append({"path": path, "rule": row["rule"], **measured})
    return {"schema": "campanile-efficacy-from-scars/v1", "epoch": EPOCH,
           "evaluated": evaluated, "skipped": skipped,
           "n_evaluated": len(evaluated), "n_skipped": len(skipped)}
