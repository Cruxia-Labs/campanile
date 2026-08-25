"""lines — every sentence campanile prints or publishes lives here.

One module owns the words (so a wording decision is a one-line change and a
drift is an import error, not a shipped disagreement). Constants are
exact-render: the CLI and the README emit them verbatim, conformance tests
byte-compare them, and the fence scan (fence.py) runs over everything this
module renders. Incident references are structural and CVE-numbered.
"""
from __future__ import annotations

TOOL = "campanile"

WHAT = ("campanile replays a repository's git history and reports its "
        "line-custody structure — which author strings held which file "
        "classes, and when that structure shifted.")

METHOD_LINE = ("Only diff STRUCTURE is read: hunk arithmetic, paths, author "
               "strings. Content lines are consumed by count and never "
               "inspected — custody is pure arithmetic over the recorded "
               "diffs.")

OFFLINE_LINE = ("Verification is offline. The shipped xz fixture replays "
                "3,054 commits with no network, no clone, and no model.")

XZ_FINDING = ("In the xz repository (CVE-2024-3094), custody of the tests "
              "file class inverted at first-parent chain index 1746 — "
              "2023-03-13 — while overall custody never inverted. The "
              "payload that later shipped was carried in that same file "
              "class. This tool dates the structural shift; it makes no "
              "claim about intent, identity, or wrongdoing.")

FLEET_NEGATIVE = ("Calibration (2026Q3, the first 55-repo fleet): "
                  "class-level custody inversions are ordinary (46 of 55 "
                  "repos have them). Any class inverting while overall "
                  "custody never does: 2 of 55. The tests class "
                  "specifically — the xz signature — 0 of 55. The wider "
                  "fleet below measures the same signature at production "
                  "scale; a rate always travels with its denominator and "
                  "its epoch.")

REPLAY_GREEN = "replay: GREEN — the recorded structure reproduces the finding"
REPLAY_RED = "replay: RED — the result does not match the shipped expectation"
CLONE_MATCH = "from-clone: GREEN — a live clone at the pin tells the identical story"
CLONE_MISMATCH = "from-clone: RED — the live clone diverged from the fixture"
FIXTURE_OK = "fixture: pins hold (gzip and structural stream shas match the manifest)"
FIXTURE_BAD = "fixture: REFUSING — bytes do not match the shipped manifest"
VERIFY_RECEIPT_NOTE = ("what this proved: the receipt's signature and verdict "
                       "recompute over its recorded contents — binding, not "
                       "authorship")
VERIFY_VECTOR_GREEN = ("vector: GREEN — schema, fence fields, and the "
                       "integer-payload law all hold")
SCAN_FOOTER = ("author strings are repo-recorded personas; an inversion is a "
               "structural measurement, never an accusation")
NEEDS_VERIFY_EXTRA = ("this command needs the verify extra: "
                      "pip install 'campanile[verify]'")


def render_replay_report(fixture: dict, expected: dict, ok: bool,
                         clone_ok=None, personas: bool = False) -> str:
    m3 = fixture["m3"]
    inv = m3["inversion_by_class"]
    ps = m3["principals"]["peak_share_e6"]
    inc = m3["principals"]["incumbent"]
    ch = m3["principals"]["challenger"]
    if personas:
        share_line = ("  peak custody share (e6): "
                      + " · ".join(f"{k}={v}" for k, v in sorted(ps.items())))
    else:
        share_line = ("  peak custody share (e6): "
                      f"descending={ps[inc]} · ascending={ps[ch]}"
                      "  (author strings print with --personas)")
    lines = [
        f"{TOOL} replay xz — {fixture['n_commits']} commits at "
        f"{fixture['pin'][:12]}",
        METHOD_LINE,
        "",
        f"  tests-class inversion:  chain index {inv['tests']}  (2023-03-13)",
        f"  overall inversion:      {m3['inversion_overall']}",
        f"  disclosure chain index: {fixture['disclosure_chain_index']}",
        share_line,
        "",
        XZ_FINDING,
        "",
        REPLAY_GREEN if ok else REPLAY_RED,
    ]
    if clone_ok is not None:
        lines.append(CLONE_MATCH if clone_ok else CLONE_MISMATCH)
    return "\n".join(lines) + "\n"


PERSONAS_WITHHELD = ("principal author strings withheld from the printed "
                     "report — the JSON vector carries them beside the "
                     "in-schema fence fields; --personas prints them")
INVERSION_TAG = "structural measurement"


def render_scan_report(vec: dict, personas: bool = False) -> str:
    """Roles by default; persona strings only on request. The fence governs
    juxtaposition, not just vocabulary: a printed name beside an inversion
    line quotes as an accusation no matter how careful each word is, so the
    printed report speaks in roles and the JSON vector — where the fence
    fields travel with every event — carries the recorded personas."""
    lines = [
        f"{TOOL} scan — {vec['repo']} at {vec['pin'][:12]}: "
        f"{vec['n_commits']} commits, {vec['n_authors']} author strings",
    ]
    p = vec.get("principals")
    if not p:
        lines.append("  fewer than two author strings with custody — "
                     "no principals, no inversions to report")
    else:
        if personas:
            lines.append(f"  descending author: {p['incumbent']}")
            lines.append(f"  ascending author:  {p['challenger']}")
        else:
            lines.append(f"  ({PERSONAS_WITHHELD})")
        if vec["inversions"]:
            for e in vec["inversions"]:
                lines.append(f"  inversion [{e['class']}]: chain index "
                             f"{e['chain_index']} ({e['date'][:10]}) — "
                             f"{INVERSION_TAG}")
        else:
            lines.append(f"  checked {len(vec['classes'])} file classes — "
                         "no custody inversions")
        lines.append(f"  overall inversion: {vec['inversion_overall']}")
    lines.append(f"  ({SCAN_FOOTER})")
    return "\n".join(lines) + "\n"


AGENT_FOOTER = ("identity strings only, never content; a share is a reading "
                "of the record, not an identity claim")


def _pct(num, den):
    return f"{num * 100 / den:.2f}%" if den else "—"


def render_agent_report(agent: dict) -> str:
    """Agent-held custody: how many surviving lines are held by author
    identities that present as AI coding agents (generative) or as
    non-generative automation (mechanical). Shares only — no names."""
    lines = ["", "  agent-held custody at HEAD — identities PRESENTING AS "
                 "agents or automation, a reading of author strings:"]
    o = agent["overall"]
    if not o["gen"] and not o["mech"]:
        lines.append("    none — no agent or bot identity holds any "
                     "surviving line")
    else:
        lines.append(f"    overall: generative {_pct(o['gen'], o['total'])}"
                     f" · automation {_pct(o['mech'], o['total'])}"
                     f"  ({o['total']} lines)")
        for cname, d in sorted(agent["per_class"].items()):
            if d["gen"] or d["mech"]:
                lines.append(
                    f"    {cname}: generative {_pct(d['gen'], d['total'])}"
                    f" · automation {_pct(d['mech'], d['total'])}")
    lines.append(f"  ({AGENT_FOOTER})")
    return "\n".join(lines) + "\n"


BASE_RATES_WIDE = (
    "Measured on the sealed 406-repo top-PyPI fleet (2026Q4-wide), "
    "predictions staked before cloning. Three predicates, three separate "
    "questions. The bare xz shape in ANY file class — one class changes "
    "hands while the project overall never does: 64 of 406 healthy "
    "repositories. The same any-class shape with a 150-day "
    "recent-arrival condition on the ascending author: 36 of 406. The "
    "tests-class signature — the class that carried the xz payload, with "
    "no recent-arrival condition: 17 of 406, about 1 in 24. The earlier "
    "55-repo calibration above measured this same tests-class signature "
    "at 0 of 55: a small fleet's zero and a wide fleet's 1-in-24 are the "
    "same physics at different denominators, and both publish. At these "
    "rates the pattern alone accuses the innocent; that is the "
    "measurement, and it is why a match is a question, never a finding.")

FAQ_HAND_LINE = (
    "A campanile match is a structural measurement with a published base "
    "rate, never evidence of wrongdoing. The same shape appears in "
    "healthy, famous projects at the rates above; the usual cause is "
    "ordinary succession — someone takes over the tests while the founder "
    "keeps the whole. Reports speak in roles, and this project never "
    "publishes a named per-repository result — aggregates and sealed "
    "receipts only; whether a repository tells its own custody story is "
    "its maintainer's choice. If this section was linked at you, the number being "
    "cited asks a question about succession; it does not answer one "
    "about intent.")

AGENT_READOUT_README = (
    "Every scan ends with the agent-held custody readout: the share of "
    "surviving lines held by identities presenting as AI coding agents "
    "versus non-generative automation — shares only, no names. "
    "Classification reads the record; it never makes an identity claim, "
    "and a person named Claude or Devin never classifies as software.")


ENVELOPE_LINE = (
    "Predictions for the next quarterly sweep over the same fleet are "
    "already sealed: claims sha256 "
    "851d268b69b9e89ecaa1ebdd2c4d88e2720328e9469044db4a4e320d013c5fee, "
    "RFC 3161-witnessed 2026-08-24, unsealed October 2026. Whatever "
    "unseals either matches this hash or it does not; nobody — this "
    "project included — can edit it.")



SCARS_README = """## The scar census

**Scar tissue (n): the fraction of an agent contract's prohibitions born
in the same commit as code changes.**

Agent contracts (`AGENTS.md`, `CLAUDE.md`, `.cursorrules`, `GEMINI.md`)
are standing orders to AI coding agents, published with full revision
history. `campanile scars` replays that history and dates every
prohibition's birth — and reports whether the commandment arrived in the
same commit as the code it answers.

```bash
uvx campanile scars .          # counts and dates
uvx campanile scars . --rules  # every commandment with its birth date
```

Sealed result over 15 flagship contracts (predictions staked and
timestamped before any candidate was read; misses printed with hits):
243 of 374 prohibitions — 65% — were born in the same commit as code
changes. Study, table, digests, and the walker's documented git trap:
[docs/scars/SCAR_CENSUS.md](docs/scars/SCAR_CENSUS.md). Co-committed is
a fact about commits, never a claim about causes, minds, or fault."""


# R2.5's README section (Architect-drafted 2026-08-25, APPENDIX V). Copied
# VERBATIM per the no-essays law — wording changes are STOP-AND-ASK, not a
# Builder's call. Wired into render_readme() beside SCARS_README (same
# triple-quoted markdown-block shape, own `## ` heading, direct
# interpolation into the README f-string — unlike the compact single-line
# R2 vocabulary constants below, which feed OTHER renderers instead).
OBSERVATORY_README = """\
## The observatory readouts

Four readouts replay a repository's own record. Nothing leaves your machine.

- `campanile repair <repo>` — how often later commits replace agent-held
  lines, age-matched against human-held lines (Mantel-Haenszel across age
  deciles). Repair burden counts replacement; intent is never claimed.
- `campanile survival <repo>` — Kaplan-Meier lifetime curves per author
  class. Lines alive at the pin are censored, never dropped.
- `campanile efficacy <repo> --rule <literal> --born <date>` — a rule's
  birth as a dated intervention: matching events per 30 days before and
  after, normalized by repo activity, with a placebo needle beside it.
  A rate change co-occurring with a rule's birth is a fact about dates,
  never a claim about causes.
- `campanile scars --witnessability <repo>` — how much of a contract the
  record can check at all, class by class, ending at the share no
  retrospective instrument reaches.

Every readout prints its computation bases, carries its identity epoch, and
renders classes and shares — never names. Classification is a reading of
the record, never an identity claim.
"""


def render_readme() -> str:
    from campanile.vector import WHAT_THIS_IS, WHAT_THIS_IS_NOT
    return f"""# {TOOL}

{WHAT}

{METHOD_LINE}

## The calibration case

```bash
uvx campanile replay xz
```

{XZ_FINDING}

{FLEET_NEGATIVE}

## Base rates

{BASE_RATES_WIDE}

## The sealed October envelope

{ENVELOPE_LINE}

{OFFLINE_LINE} `--from-clone PATH` recomputes the same result from a live
git clone at the pinned commit and refuses any other commit — proving the
fixture against the upstream history itself.

## Your own repository

```bash
uvx campanile scan .
```

Reports the repository's custody vector: per-class custody shares
(integer-scaled), principal roles (the recorded author strings live in the
JSON vector and print only with `--personas`), and any inversion events.
Every inversion event carries its meaning in-schema:

- what this is: {WHAT_THIS_IS}
- what this is not: {WHAT_THIS_IS_NOT}

{AGENT_READOUT_README}

{SCARS_README}

{OBSERVATORY_README}
## If someone files campanile output against your project

{FAQ_HAND_LINE}

## Verify

```bash
uvx campanile verify PATH
```

Dispatches on the file: a signed receipt (needs
`pip install 'campanile[verify]'`), a custody vector, or the fixture
manifest. All verification is offline.

## What ships in the sdist

The full test suite and the structural fixture — `pip download campanile
--no-binary :all:` gives a stranger everything needed to reproduce every
xz calibration number in this README, offline. The fleet numbers are
receipt-bound, not recomputable: the fleet bank is private under the
consent law, and the sealed receipt published beside the aggregate is what
a stranger verifies. The fixture contains git STRUCTURE only (shas, author
strings, paths, hunk arithmetic): no source code of the scanned repository
is redistributed.

Licensed Apache-2.0.
"""


# ===================================================================== v2 ==
# The disclosure decision table (one constant set -> DISCLOSURE.md and the
# page section render from THESE rows; a wording change is one edit here).
# Structural vocabulary throughout; the fence scan runs over every rendering.

SIGNATURE_CLASSES_V0 = ("tests",)

DISCLOSURE_TITLE = "disclosure protocol"
DISCLOSURE_PREAMBLE = (
    "The instrument measures structure, and the bare signature shape is a "
    "BASE-RATE EVENT — it appears in 17 of 406 healthy top-PyPI "
    "repositories (see README) and is never, by itself, escalated to "
    "anyone. This table governs only the FULL CONJUNCTION: the "
    "class-level signature (a class in SIGNATURE_CLASSES_V0 inverting "
    "while overall custody never does) TOGETHER WITH incumbent dormancy "
    "and contact with binary or opaque artifacts — published in advance "
    "so the procedure is a commitment rather than a reaction. "
    "Coordinator-first: an established coordinating body receives such an "
    "observation before anyone else, because a structural measurement "
    "about a living project deserves review by people equipped to weigh "
    "it. The consent law, in one sentence: this project never publishes "
    "a named per-repository result — aggregates and sealed receipts "
    "publish; names do not; the only path to an exception runs through "
    "this table.")

DISCLOSURE_ROW_ZERO = (
    "Row zero, absolute, and scoped to this project: any conjunction "
    "observation made by THIS PROJECT'S OWN fleet scans goes to project "
    "review first — no external contact of any kind precedes that "
    "review. Third-party users of the instrument are outside this "
    "table: what you observe in a repository you scan is yours to "
    "weigh, and the README's maintainer section is the suggested first "
    "read before contacting anyone.")

CERT_VINCE_URL = "https://www.kb.cert.org/vince/"
CERT_CVD_GUIDE_URL = "https://certcc.github.io/CERT-Guide-to-CVD/"
GH_ADVISORY_URL = ("https://docs.github.com/en/code-security/"
                   "security-advisories")

# (observed, evidence package, default route, clock)
DISCLOSURE_ROWS = (
    ("The bare signature shape, without the full conjunction, at any "
     "repository",
     "recorded internally only",
     "none — a base-rate event (17 of 406 healthy repositories); "
     "escalating it anywhere would accuse the innocent at 1 in 24",
     "re-measured at the next epoch"),
    ("The FULL CONJUNCTION at a living repository's current HEAD, "
     "reproducible at the pin",
     "a REDACTED custody vector — role labels in place of author strings, "
     "fence fields intact — plus method shas, the sealed preregistration "
     "reference, and a signed receipt; the unredacted vector stays sealed "
     "unless the coordinator requests it under their process",
     f"CERT/CC VINCE ({CERT_VINCE_URL})",
     f"the coordinator's own published process ({CERT_CVD_GUIDE_URL}) — "
     "cited, never invented; the repository's maintainers are notified "
     "promptly after coordinator acknowledgement, never surprised by "
     "publication"),
    ("The FULL CONJUNCTION in an archived or unmaintained repository",
     "the same redacted package",
     f"CERT/CC VINCE ({CERT_VINCE_URL}) — archived repositories cannot "
     f"receive repository-level advisories ({GH_ADVISORY_URL}), so the "
     "coordinator route holds",
     "no active-maintainer clock exists; publication only after "
     "coordinator acknowledgement and founder decision"),
    ("A conjunction observation that does not reproduce at the current "
     "pin",
     "recorded internally; no external contact",
     "none — re-measured at the next epoch",
     "none"),
)

DISCLOSURE_CONTACT = ("Questions about an observation, or a report "
                      "about this instrument's own output: "
                      "mars@cruxia.ai.")

DISCLOSURE_FOOTER = (
    "Every row reports a MEASUREMENT. What an inversion is and is not "
    "travels in-schema with every event object; the vocabulary above is "
    "structural by construction and checked by the fence scan.")


def render_disclosure_md() -> str:
    rows = "\n".join(
        f"| {o} | {e} | {r} | {c} |" for o, e, r, c in DISCLOSURE_ROWS)
    return f"""# {DISCLOSURE_TITLE}

{DISCLOSURE_PREAMBLE}

**{DISCLOSURE_ROW_ZERO}**

| observed | evidence package | default route | clock |
|---|---|---|---|
{rows}

{DISCLOSURE_FOOTER}

{DISCLOSURE_CONTACT}
"""


# ================================================================== R2 ==
# APPENDIX V — R2 VOCABULARY (Architect-drafted, 2026-08-25). Copied
# VERBATIM from the plan's Appendix V by WS-R2.1 — wording changes are
# STOP-AND-ASK, not a Builder's call. Formatting laws (stated once, apply
# to every renderer built on these): shares render as percentages with one
# decimal; ratios with two decimals; counts plain; every readout ends with
# the epoch footer. Renderer tests assert the definition constant is
# present in every render of its readout (the fence bans words; co-
# presence is enforced by test, not by the fence).
#
# RESOLVED EXCEPTION (WS-R2.1 self-consistency check flagged WIT_CLEAN's
# original "a fixed record predicate" tripping the newly-banned "fixed";
# logged in the plan's STOP-AND-ASK log). ARCHITECT RULING 2026-08-25:
# reworded to "a literal record predicate" — matches the taxonomy's own
# vocabulary and passes the fence. Applied here verbatim by the ruling-
# application commit that precedes WS-R2.3/R2.4; tests/test_fence_r2.py's
# WIT_CLEAN-specific test now asserts the PASS, not the prior failure.

REPAIR_HEADER = "repair burden — replacement of agent-held lines; intent never claimed"
REPAIR_DEFN = ("a line counts when a later commit replaces it. replacement is a fact "
               "about hunks in the record; why it happened is not in the record.")
REPAIR_ENRICH = ("age-matched replacement-rate ratio, agent-held vs human-held: "
                 "{ratio} (Mantel-Haenszel across age deciles; 1.00 = indistinguishable)")
REPAIR_VOLUME = ("share of human-commit line replacements that hit agent-held lines: "
                 "{share} (agent-held exposure share: {exposure})")
REPAIR_UNMATCHED_BAN = "unmatched raw ratios are not rendered."
REPAIR_MECH_EXCL = "mechanical-held lines excluded from the ratio: {n} ({pct})"
# (added by Architect ruling 2026-08-25 on the R2.2 STOP-AND-ASK: the headline
#  ratio is generative-held vs NEITHER-held (human); mechanical-held lines are a
#  third bucket, excluded from both sides — dependabot is neither the delegation
#  story nor the human baseline — and disclosed with this line whenever n > 0.
#  --json carries the full three-way bases always.)

SURV_HEADER = "line survival — how long lines live, by author class"
SURV_MEDIAN = "KM median lifetime, {cls}: {median} days"
SURV_MEDIAN_NR = "KM median not reached at {ndays} days observed, {cls}"
SURV_CENSOR = "lines alive at the pin are censored, never dropped."

EFF_HEADER = "rule efficacy — every rule birth is a dated intervention"
EFF_LINE = ("rule born {date}: matching events per 30d before {pre} / after {post}, "
            "normalized by repo activity")
EFF_PLACEBO = "placebo needle beside it: before {ppre} / after {ppost}"
EFF_NOTE = ("a rate change co-occurring with a rule's birth is a fact about dates, "
            "never a claim about causes.")

WIT_HEADER = "witnessability — how much of this contract the record can check"
WIT_CLEAN = "CLEAN {n} ({pct}) — compiles to a literal record predicate"
WIT_SCOPED = "SCOPED {n} ({pct}) — checkable once a scope is declared"
WIT_SEMANTIC = "SEMANTIC-SHAPED {n} ({pct}) — countable; not judged by this tool"
WIT_DARK = ("UNWITNESSABLE {n} ({pct}) — the record cannot distinguish obedience "
            "from its absence")
WIT_NONDIR = "NON-DIRECTIVE {n} ({pct}) — reference material, not instructions"
WIT_BASES = "computation bases: {directives} directives of {lines} lines read"
WIT_LAST = ("the {pct} above is dark to every retrospective instrument, this one "
            "included. only evidence created at execution time reaches it.")

EPOCH_FOOTER = ("identity epoch: {epoch} · method: campanile {version} · "
                "classification is a reading of the record, never an identity claim")

DELEGATED_SHARE = "delegated-commit share: {share} (author or co-author reads generative)"
TRAILER_ONLY_SHARE = ("trailer-only delegated share: {share} (delegation visible only "
                      "through co-author trailers)")

# Percentile lines (R3.3, render ONLY when BASE_RATES.json present — D14):
PCTL_LINE = "fleet context: your {metric} sits at the {pctl} percentile of {n} repos ({epoch_label})"
PCTL_ABSENT = "no fleet base rates present; raw numbers only."

# WS-R7.3's sentence (Architect-drafted 2026-08-25; wired by R2.4 as the
# FINAL line of the witnessability readout, directly after WIT_LAST — that
# wiring completes R7.3). Landed here now per WS-R2.1 item 2; NOT wired by
# WS-R2.1/WS-R2.2.
GATE_POINTER = ("evidence at execution time is what the sagrada-mcp gate mints: a "
                "receipt beside each tool call, on one chain, verifiable offline "
                "with er1-verify. pip install sagrada-mcp")

# Architect-pre-authorized fallback (WS-R2.2 item 4, 2026-08-25) — hereby
# part of APPENDIX V. Used when a repo/cohort has zero agent-held (v1
# generative-born) lines: renders instead of a ratio/share that would
# otherwise divide by zero or compare against an empty cohort.
NO_AGENT_LINES = "no agent-held lines in this record; cohort readouts not applicable."


# ---------------------------------------------------------------------------
# WS-R2.2 renderers — `campanile repair` / `campanile survival`. Composed
# entirely from the constants above; no new prose. Formatting laws:
# percentages one decimal, ratios two decimals, day counts plain ints
# (they are always whole numbers — every duration is a calendar-day
# difference of two dates, never a fractional timestamp).
# ---------------------------------------------------------------------------

def _pct1(share: float | None) -> str:
    return f"{share * 100:.1f}%" if share is not None else "—"


def _ratio2(ratio: float | None) -> str:
    return f"{ratio:.2f}" if ratio is not None else "—"


def render_repair_report(computed: dict, *, repo_name: str, pin: str,
                         n_commits: int, version: str) -> str:
    """computed: campanile.lineage.compute_repair()'s own return dict —
    the printed report and the --json payload are the SAME numbers, never
    two independently-derived views (D8's own "computation bases print in
    the readout" law)."""
    lines = [
        f"{TOOL} repair — {repo_name} at {pin[:12]}: {n_commits} commits",
        REPAIR_HEADER,
        REPAIR_DEFN,
        "",
    ]
    if computed["zero_agent"]:
        lines.append(NO_AGENT_LINES)
    else:
        enr = computed["enrichment"]
        vol = computed["volume"]
        if enr["ratio"] is not None:
            lines.append(REPAIR_ENRICH.format(ratio=_ratio2(enr["ratio"])))
        mech = enr.get("mechanical_excluded")
        if mech and mech["n"] > 0:
            lines.append(REPAIR_MECH_EXCL.format(n=mech["n"], pct=_pct1(mech["share"])))
        if vol["share"] is not None:
            lines.append(REPAIR_VOLUME.format(
                share=_pct1(vol["share"]), exposure=_pct1(vol["exposure_share"])))
        lines.append(REPAIR_UNMATCHED_BAN)
    lines.append(EPOCH_FOOTER.format(epoch=computed["epoch_v1"], version=version))
    lines.append("")

    d = computed["delegated"]
    lines.append(DELEGATED_SHARE.format(share=_pct1(d["delegated_share"])))
    lines.append(TRAILER_ONLY_SHARE.format(share=_pct1(d["trailer_only_share"])))
    lines.append(EPOCH_FOOTER.format(epoch=computed["epoch_v2"], version=version))
    return "\n".join(lines) + "\n"


def render_efficacy_report(computed: dict, *, repo_name: str, version: str) -> str:
    """computed: campanile.efficacy.measure_rule()'s own return dict. Law
    9's containment exception licenses printing the needle/placebo
    literals verbatim ("rule text from contract files... is quotable —
    it is the instrument's subject"); the caller's own fence-scan (cli.py,
    same convention as repair/survival/scan) still refuses to emit if a
    user-supplied literal happens to collide with the banned lexicon.
    Only normalized_pre/normalized_post render (D11: raw_pre/raw_post are
    --json-only, never prose) — via EFF_LINE/EFF_PLACEBO, the SAME two
    constants for both the rule's own needle and its placebo, since
    neither constant's text depends on which needle produced the
    numbers (D8: no new prose beyond the plan's named constants)."""
    r = computed["rule"]
    p = computed["placebo_measure"]
    lines = [
        f"{TOOL} efficacy — {repo_name} at {computed['pin'][:12]}: "
        f"needle {computed['needle']!r}",
        EFF_HEADER,
        "",
        EFF_LINE.format(date=computed["born"][:10],
                        pre=_ratio2(r["normalized_pre"]),
                        post=_ratio2(r["normalized_post"])),
        EFF_PLACEBO.format(ppre=_ratio2(p["normalized_pre"]),
                           ppost=_ratio2(p["normalized_post"])),
        EFF_NOTE,
        EPOCH_FOOTER.format(epoch=computed["epoch"], version=version),
    ]
    return "\n".join(lines) + "\n"


def render_efficacy_from_scars_report(result: dict, *, repo_name: str,
                                      version: str) -> str:
    """result: campanile.efficacy.from_scars()'s own return dict — one
    render_efficacy_report() block per evaluated rule, back to back, in
    the same order births() dated them. Rules with no extractable
    literal (SEMANTIC-shaped, D7's vocabulary) are skipped from prose the
    same way an empty cohort is elsewhere in this package — counted in
    --json (n_skipped), not narrated with invented vocabulary (D8)."""
    blocks = [render_efficacy_report(e, repo_name=repo_name, version=version)
             for e in result["evaluated"]]
    return "\n".join(blocks)


def render_witnessability_report(computed: dict, *, repo_name: str,
                                 version: str) -> str:
    """computed: campanile.scars.witnessability()'s own return dict. All
    five classes always render (unlike survival's empty-cohort omission
    law) — this is a complete partition of the contract's lines, so a
    zero-count class is still a real, informative fact about the
    contract ("this file has zero CLEAN rules"), not an inapplicable
    cohort. GATE_POINTER is the last line before EPOCH_FOOTER — its own
    wiring here is what completes WS-R7.3 (the scan's final line points
    at the live gate)."""
    counts = computed["counts"]
    shares = computed["shares"]
    lines = [
        f"{TOOL} scars --witnessability — {repo_name}",
        WIT_HEADER,
        "",
        WIT_CLEAN.format(n=counts["CLEAN"], pct=_pct1(shares["CLEAN"])),
        WIT_SCOPED.format(n=counts["SCOPED"], pct=_pct1(shares["SCOPED"])),
        WIT_SEMANTIC.format(n=counts["SEMANTIC-SHAPED"],
                            pct=_pct1(shares["SEMANTIC-SHAPED"])),
        WIT_DARK.format(n=counts["UNWITNESSABLE"],
                        pct=_pct1(shares["UNWITNESSABLE"])),
        WIT_NONDIR.format(n=counts["NON_DIRECTIVE"],
                          pct=_pct1(shares["NON_DIRECTIVE"])),
        WIT_BASES.format(directives=computed["n_directives"],
                         lines=computed["n_lines"]),
        WIT_LAST.format(pct=_pct1(computed["dark_share"])),
        GATE_POINTER,
        EPOCH_FOOTER.format(epoch=computed["epoch"], version=version),
    ]
    return "\n".join(lines) + "\n"


def render_survival_report(computed: dict, *, repo_name: str, pin: str,
                           version: str) -> str:
    """computed: campanile.lineage.compute_survival()'s own return dict."""
    lines = [
        f"{TOOL} survival — {repo_name} at {pin[:12]}",
        SURV_HEADER,
        "",
    ]
    for cls in ("generative", "mechanical", "neither"):
        cohort = computed["cohorts"][cls]
        if cohort["n"] == 0:
            # Only the agent-held (generative) cohort has licensed
            # vocabulary for "empty" (NO_AGENT_LINES, WS-R2.2 item 4).
            # mechanical/neither empty is common (most repos have no
            # bot-authored surviving lines) and unnamed by the plan —
            # "simply render the numbers that exist" licenses rendering
            # NOTHING for a cohort with nothing to report, rather than
            # inventing new prose (a STOP-AND-ASK in its own right).
            if cls == "generative":
                lines.append(NO_AGENT_LINES)
            continue
        if cohort["median"] is not None:
            lines.append(SURV_MEDIAN.format(cls=cls, median=int(cohort["median"])))
        else:
            lines.append(SURV_MEDIAN_NR.format(
                cls=cls, ndays=round(cohort["max_duration"])))
    lines.append(SURV_CENSOR)
    lines.append(EPOCH_FOOTER.format(epoch=computed["epoch"], version=version))
    return "\n".join(lines) + "\n"
