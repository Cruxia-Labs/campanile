"""scars — the birth record of an instruction file.

An agent contract (AGENTS.md, CLAUDE.md, .cursorrules, GEMINI.md) is a
set of standing orders with a full public revision history. This module
replays that history and dates every prohibition's BIRTH — the commit
that first added it — and reports whether the birth commit also changed
code. A prohibition born alongside a code change is CO-COMMITTED: the
commandment and the correction arrived together. Co-committed is a fact
about commits, never a claim about causes, minds, or fault.

Scar tissue (n): the fraction of a contract's prohibitions that were
born in the same commit as code changes.

Pure stdlib + the git binary. Reads structure and the contract file
itself; author identities are never read, stored, or printed.

One law learned the hard way and enforced here: `git log --follow
--reverse` silently truncates history to a single commit. The walker
takes git's forward order and reverses in Python.
"""
from __future__ import annotations

import difflib
import re
import subprocess
from pathlib import Path

CONTRACT_NAMES = ("AGENTS.md", "CLAUDE.md", ".cursorrules", "GEMINI.md")
PROHIB = re.compile(r"\b(never|do not|don't|must not|forbidden)\b", re.I)
MIN_RULE_LEN = 15


def _git(repo: str, *args: str, timeout: int = 300) -> str:
    try:
        return subprocess.run(
            ["git", "-C", repo, *args], capture_output=True, timeout=timeout
        ).stdout.decode("utf-8", "replace")
    except Exception:
        return ""


def find_contracts(repo: str) -> list[str]:
    """Files at HEAD whose basename is a known contract name (works on
    worktrees and bare clones alike)."""
    out = _git(repo, "ls-tree", "-r", "--name-only", "HEAD")
    return sorted(p for p in out.splitlines()
                  if Path(p).name in CONTRACT_NAMES)


def births(repo: str, path: str) -> list[dict]:
    """Every prohibition birth in the contract's full history.

    Returns dicts: rule, date (UTC day), commit, co_committed (bool),
    n_other_files (int). Deduplicated by normalized rule prefix so a
    rule that moves within the file is born once.
    """
    hist = [ln.split(None, 1) for ln in
            _git(repo, "log", "--follow", "--format=%H %cs", "--",
                 path).splitlines()[::-1] if ln.strip()]
    prev: list[str] = []
    seen: set[str] = set()
    out: list[dict] = []
    for sha, date in hist:
        cur = _git(repo, "show", f"{sha}:{path}", timeout=120)
        if not cur:
            continue  # unreadable at this commit (rename hop); next wins
        cur_lines = cur.splitlines()
        adds = [ln[2:].strip() for ln in difflib.ndiff(prev, cur_lines)
                if ln.startswith("+ ")]
        prev = cur_lines
        born_here = []
        for a in adds:
            if PROHIB.search(a) and len(a) > MIN_RULE_LEN:
                key = re.sub(r"\W+", "", a.lower())[:60]
                if key not in seen:
                    seen.add(key)
                    born_here.append(a)
        if not born_here:
            continue
        other = [f for f in _git(repo, "show", "--name-only", "--format=",
                                 sha, timeout=120).splitlines()
                 if f.strip() and Path(f.strip()).name not in CONTRACT_NAMES]
        for a in born_here:
            out.append({"rule": a, "date": date, "commit": sha[:12],
                        "co_committed": bool(other),
                        "n_other_files": len(other)})
    return out


def census(repo: str) -> dict:
    """The scar census of one repository's contracts."""
    files = []
    for path in find_contracts(repo):
        b = births(repo, path)
        co = sum(1 for x in b if x["co_committed"])
        files.append({"path": path, "births": len(b), "co_committed": co,
                      "records": b})
    tot = sum(f["births"] for f in files)
    co = sum(f["co_committed"] for f in files)
    return {"contracts": files, "births": tot, "co_committed": co}


def render(repo_name: str, cen: dict, full: bool = False) -> str:
    """The report. Dates and counts; rule text only with --rules."""
    lines = []
    if not cen["contracts"]:
        lines.append(f"campanile scars — {repo_name}: no agent contract "
                     f"found ({', '.join(CONTRACT_NAMES)})")
        return "\n".join(lines) + "\n"
    for f in cen["contracts"]:
        n, co = f["births"], f["co_committed"]
        pct = f"{100 * co // n}%" if n else "—"
        lines.append(f"{f['path']}: {n} prohibition births, "
                     f"{co} co-committed with code changes ({pct})")
        for r in f["records"] if full else f["records"][:0]:
            mark = "±" if r["co_committed"] else " "
            lines.append(f"  {r['date']} {mark} {r['rule'][:100]}")
    n, co = cen["births"], cen["co_committed"]
    if n:
        lines.append(f"scar tissue: {co}/{n} prohibitions born in the same "
                     f"commit as code changes ({100 * co // n}%)")
    lines.append("")
    lines.append("co-committed is a fact about commits — the rule and the "
                 "change arrived together. it is a reading of the record, "
                 "never a claim about causes or intent.")
    return "\n".join(lines) + "\n"


# ============================================================== WS-R2.4 ==
# --witnessability (D7): a deterministic taxonomy classifying every
# DIRECTIVE line of a contract by how much the git record can check it.
# Additive only — everything above this line is byte-identical to before
# this workstream; existing `census`/`births`/`render`/`find_contracts`
# outputs, tests, and CONTRACT_NAMES/PROHIB/MIN_RULE_LEN are untouched.
#
# Ports the frozen prereg_reconciliation_2026Q3 study's spirit
# (telescope/reconcile_rules/TAXONOMY.md: UNWITNESSABLE / WITNESSABLE_CLEAN
# / WITNESSABLE_SCOPED / SEMANTIC) with one deliberate fix, named in the
# plan itself: a DIRECTIVE GATE runs FIRST, so a line that never gave an
# instruction at all (a heading, a comment, plain reference prose) is
# NON_DIRECTIVE rather than entering the frozen study's own disclosed "ND
# over-capture" defect (that study's sampler treated every line matching
# its own CHECKABLE regex as a rule candidate, no separate gate).
#
# THE METHOD (published here, per this workstream's own instruction):
#
#   DIRECTIVE_KEYWORDS_RE = r"\b(never|do not|don't|must|must not|always|
#                               only|forbidden|required?)\b"  (case-insensitive)
#
#   ...OR the line starts with an imperative verb form: after stripping a
#   leading list/markdown marker (-,*,>,#,digits,.,()) the first word is
#   NOT one of a small closed set of common non-verb sentence openers
#   (_IMPERATIVE_NON_VERB_OPENERS: articles, pronouns, forms of "to be", a
#   handful of prepositions/conjunctions) and does NOT end in -ing/-ed/-s
#   (present participle, past tense, and 3rd-person-singular present are
#   none of them imperative mood). This is a coarse, DISCLOSED heuristic —
#   no POS tagger exists in pure stdlib (law 11) — that only WIDENS the
#   gate: it runs only after the keyword regex has already failed, so it
#   can add a NON_DIRECTIVE->directive reading but never remove one the
#   keyword regex already found. Known failure shapes: an irregular verb
#   whose base form happens to look inflected already ("Read the docs
#   first" — "Read" doesn't end in -s/-ed/-ing, so this correctly gates
#   in; a rarer case like "Cut corners never" would gate in on "Cut" too,
#   correctly) is handled fine; a capitalized non-verb noun opening a
#   sentence outside the closed exclusion list ("Postconditions must
#   hold...") is caught by the KEYWORD regex ("must") before the
#   heuristic ever runs, so the two mechanisms cover each other's gaps in
#   the common case.
#
# PRECEDENCE REVERSAL (Architect ruling, 2026-08-25): the paragraph below
# describing CLEAN and SCOPED as beating UNWITNESSABLE was this estate's
# original ruling (WS-R2.4), and it was WRONG — shown empirically, not
# just re-argued. Under that ruling, BerriAI/litellm's dark share read
# 3.1% (see the WS-R2.4 shipped-note in the plan). The sealed
# prereg_reconciliation_2026Q3 taxonomy study — a richer classifier, run
# over a flagship sample — read 46% unwitnessable on the same underlying
# concept. The gap is precedence, not noise: a directive like "always run
# tests before committing" is built from literal words, but OBEDIENCE to
# it is order-shaped — the record left behind is byte-identical whether
# the order was honored or not. A literal token tells you WHAT was
# touched; it says nothing about WHEN relative to some other event, and
# WHEN is exactly what a line-level git record cannot see. Per the frozen
# taxonomy's own order test, order-shape wins. Classes are now tested IN
# THIS ORDER (first match wins):
#
#   UNWITNESSABLE — contains a process/order/timing word: r"\b(before|
#     after|first|then|prior|once|when|while|during)\b" (case-
#     insensitive) — the frozen taxonomy's own order test, now tested
#     FIRST (the reversal above). A line carrying an order word is
#     UNWITNESSABLE regardless of whether it ALSO carries a CLEAN literal
#     or a SCOPED marker: naming the file or the token doesn't make
#     obedience checkable when the thing actually at issue is sequencing.
#   CLEAN — not UNWITNESSABLE, and contains a literal token of length >= 6
#     that appears verbatim as a quoted string, a backticked token, or a
#     path-shaped token (a dotted filename such as "docs/SPEC.md" or
#     "SPEC.md" — NOT a bare directory and NOT a glob, both of which are
#     SCOPED's signal instead). A judgment call, logged (not a fresh
#     STOP-AND-ASK: no protected file, isolated, one regex to change if
#     reversed), UNCHANGED by the precedence reversal above: a BARE,
#     unquoted/unbacktick/non-path word — even a long, code-shaped one
#     like "UNSAFE_CALL" — does NOT qualify as CLEAN on its own. Reasons:
#     (1) the plan's own definition enumerates exactly three literal
#     SHAPES ("a quoted string, backticked token, or path-shaped token")
#     without an "e.g."/"such as" hedge, reading as exhaustive rather than
#     illustrative; (2) a bare-length->=6-chars test would make SEMANTIC-
#     SHAPED nearly empty for any ordinary English sentence (most
#     substantive prose has SOME word over 6 letters that is not a code
#     literal — "helpful", "quality", "consistent" — defeating the class's
#     purpose); (3) the D16 fixture's own rule text was deliberately
#     designed so its bare mention ("UNSAFE_CALL") is NOT the same string
#     as the actual violation-detecting needle ("UNSAFE_CALL(") — WS-R2.3
#     leans on this exact gap for its --from-scars contamination guard,
#     which only makes sense if a bare in-prose mention is not itself
#     treated as a ready-made compilable predicate.
#   SCOPED — not UNWITNESSABLE, not CLEAN, but contains a path/glob scope
#     marker: a token containing "*" (a glob), or a bare directory-shaped
#     token ending in "/" (e.g. "tests/", "under src/").
#   SEMANTIC-SHAPED — everything else: a real directive with no order
#     word, no literal core, and no declared scope.
#
# Precedence is therefore: NON_DIRECTIVE gate first; then UNWITNESSABLE
# (order-shaped); then CLEAN; then SCOPED; else SEMANTIC-SHAPED.
# ---------------------------------------------------------------------------

DIRECTIVE_KEYWORDS_RE = re.compile(
    r"\b(never|do not|don't|must|must not|always|only|forbidden|required?)\b",
    re.I,
)

_IMPERATIVE_NON_VERB_OPENERS = frozenset({
    "the", "a", "an", "this", "that", "these", "those", "it", "its",
    "we", "you", "they", "he", "she", "i", "there", "here",
    "one", "every", "each", "all", "some", "no", "none", "any",
    "if", "when", "while", "before", "after", "since", "because",
    "for", "in", "on", "at", "by", "with", "without", "from", "to", "of",
    "is", "are", "was", "were", "be", "been", "being",
})
_LEADING_MARKER_RE = re.compile(r"^[\s\-*>#\d.()]+")
_FIRST_WORD_RE = re.compile(r"[A-Za-z']+")
# A markdown HEADING is a title/label, not a sentence — "# Contract" must
# not register as an imperative just because "contract" also happens to
# be a valid bare verb form. The keyword regex still applies normally to
# headings (a heading literally reading "## Never do this" still gates
# in) — only the fuzzy heuristic is disabled for them. Found empirically
# while smoke-testing against the D16 fixture's own "# Contract" line,
# not designed in from first principles — logged, not a STOP-AND-ASK
# (isolated to this one heuristic function, no protected file, easily
# reverted).
_HEADING_RE = re.compile(r"^\s*#+\s")
# "Before X, do Y" / "After X, never Z" / "When X, always Y": a leading
# SUBORDINATE clause's own opener ("before"/"after"/...) is correctly
# excluded from _IMPERATIVE_NON_VERB_OPENERS (it is genuinely not a verb)
# — but checking ONLY the line's very first word then means the whole,
# extremely common two-clause instruction pattern is invisible to the
# heuristic, even though its MAIN clause ("do Y") is imperative. Skip
# past a recognized leading clause (up through its comma) and test the
# word that follows instead. Found the same way as the heading fix
# above — empirically, via a hand-designed UNWITNESSABLE test case that
# silently fell to NON_DIRECTIVE until this was added.
_CLAUSE_LEAD_RE = re.compile(
    r"^\s*(before|after|since|because|when|while|once|during|prior to)\b"
    r"[^,]*,\s*", re.I,
)


def _starts_with_imperative_verb(line: str) -> bool:
    if _HEADING_RE.match(line):
        return False
    stripped = _LEADING_MARKER_RE.sub("", line)
    m = _CLAUSE_LEAD_RE.match(stripped)
    if m:
        stripped = stripped[m.end():]
    m = _FIRST_WORD_RE.match(stripped)
    if not m:
        return False
    word = m.group(0).lower()
    if word in _IMPERATIVE_NON_VERB_OPENERS or len(word) < 3:
        return False
    if word.endswith("ing") or word.endswith("ed"):
        return False
    if word.endswith("s") and not word.endswith("ss"):
        return False
    return True


def is_directive(line: str) -> bool:
    """The DIRECTIVE GATE: keyword regex first, the imperative-verb
    heuristic second (only ever widens, never narrows — see module
    comment above)."""
    if DIRECTIVE_KEYWORDS_RE.search(line):
        return True
    return _starts_with_imperative_verb(line)


CLEAN, SCOPED, SEMANTIC, UNWITNESSABLE, NON_DIRECTIVE = (
    "CLEAN", "SCOPED", "SEMANTIC-SHAPED", "UNWITNESSABLE", "NON_DIRECTIVE",
)

# Named per D19 (every rendered number carries its epoch) — a Builder-
# defined tag, same pattern as lineage.EPOCH_V1_AUTHOR / efficacy.EPOCH /
# agent_identity_v2.EPOCH: not part of APPENDIX V's literal constant
# text (EPOCH_FOOTER's {epoch} slot is a generic template), just this
# instrument's own methodology-versioning string.
WITNESSABILITY_EPOCH = "witnessability_v1"

_QUOTED_LITERAL_RE = re.compile(r"`([^`]{6,})`|\"([^\"]{6,})\"|'([^']{6,})'")
_GLOB_RE = re.compile(r"[\w.-]*\*[\w./*-]*")
_FILE_PATH_RE = re.compile(r"\b[\w-]+(?:/[\w-]+)*\.[A-Za-z0-9]{1,6}\b")
_DIR_SCOPE_RE = re.compile(r"\b[\w.-]+/(?:[\w.-]+/)*")
_ORDER_WORDS_RE = re.compile(
    r"\b(before|after|first|then|prior|once|when|while|during)\b", re.I)


def classify_directive_line(line: str) -> str:
    """One line -> UNWITNESSABLE / CLEAN / SCOPED / SEMANTIC-SHAPED /
    NON_DIRECTIVE. See the module comment above ("THE METHOD") for the
    published regexes and the precedence order (REVERSED by Architect
    ruling 2026-08-25: order-shape now wins over a literal token — see
    the "PRECEDENCE REVERSAL" note above)."""
    if not is_directive(line):
        return NON_DIRECTIVE

    if _ORDER_WORDS_RE.search(line):
        return UNWITNESSABLE

    if _QUOTED_LITERAL_RE.search(line):
        return CLEAN
    m = _FILE_PATH_RE.search(line)
    if m and not _GLOB_RE.search(m.group(0)) and len(m.group(0)) >= 6:
        return CLEAN

    if _GLOB_RE.search(line) or _DIR_SCOPE_RE.search(line):
        return SCOPED

    return SEMANTIC


def witnessability(repo: str) -> dict:
    """Classify every non-blank line of every contract file at HEAD.
    Reads via `git show HEAD:<path>` (not the filesystem) — works on
    bare clones and worktrees alike, matching find_contracts()'s own
    convention. Line content is never stored beyond this function's own
    return dict — counts and class names only travel further (law 9);
    callers (cli.py, tests) must not print `records` to any persisted
    artifact, matching the same containment discipline already applied
    elsewhere in this module."""
    classes = (CLEAN, SCOPED, SEMANTIC, UNWITNESSABLE, NON_DIRECTIVE)
    counts = {c: 0 for c in classes}
    n_lines = 0
    records = []
    for path in find_contracts(repo):
        text = _git(repo, "show", f"HEAD:{path}")
        for line in text.splitlines():
            if not line.strip():
                continue
            n_lines += 1
            cls = classify_directive_line(line)
            counts[cls] += 1
            records.append({"path": path, "class": cls})

    n_directives = sum(counts[c] for c in classes if c != NON_DIRECTIVE)
    dark_n = counts[UNWITNESSABLE]

    def share(n):
        return (n / n_lines) if n_lines else None

    return {
        "schema": "campanile-witnessability/v1",
        "epoch": WITNESSABILITY_EPOCH,
        "n_lines": n_lines,
        "n_directives": n_directives,
        "counts": counts,
        "shares": {c: share(counts[c]) for c in classes},
        "dark_share": share(dark_n),
        "method": {
            "directive_keywords": DIRECTIVE_KEYWORDS_RE.pattern,
            "order_words": _ORDER_WORDS_RE.pattern,
        },
        "records": records,
    }
