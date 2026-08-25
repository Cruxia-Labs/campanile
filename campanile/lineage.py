"""lineage — the event-stream consumer `repair` and `survival` share (D1,
WS-R2.2).

Runs `replay()` exactly ONCE (law: one physics, D1) and turns its
commit/hunk event streams into per-line OBSERVATIONS: for every line ever
born, how long it lived (duration_days) and whether it died
(event_observed) or is still alive at the pin (censored). Every
observation also carries its BIRTH COHORT — the v1 class of the commit
that bore it — and, for dead lines, its KILLER COHORT — the v1 class of
the commit that replaced it. Custody attribution stays v1-only (D6): birth
cohort is never read from a v2 trailer.

A SEPARATE, single extra `git log --no-merges` pass (following the
archived pilot's format-string pattern, telescope/observatory_pilot/
pilot.py) supplies what replay()'s own Commit dataclass never carries —
author email and Co-authored-by trailers — keyed by sha. This is where v2
delegation (agent_identity_v2.classify_commit) is computed, at COMMIT
granularity, for every first-parent commit. `--no-merges` is this
workstream's own explicit instruction (matching the pilot exactly): a
merge commit's sha is simply absent from this pass, so a merge commit's
v1 classification falls back to author-name-only (classify(name, None) —
correct whenever the name alone is unambiguous, which is every merge in
the D16 fixture) and its v2 reading sees zero co-author trailers (a
reasonable, documented approximation — Co-authored-by trailers on merge
commits are themselves unusual). Dates come ONLY from replay()'s own
Commit.date (law: "Dates: committer dates from the replay's Commit.date")
— this second pass never supplies %at/%cI, only identity fields.

Pure collection + light, deterministic transforms — no MH/KM math here
(that stays in campanile.survival, which never imports campanile.replay,
its own stated law). compute_repair()/compute_survival() below turn
LineageData into the exact numbers repair/survival render; cli.py stays a
thin dispatcher (existing convention: custody.run_custody, scars.census).
"""
from __future__ import annotations

import subprocess
from dataclasses import dataclass, field
from datetime import date as _date

from campanile import agent_identity_v2
from campanile.agent_identity import classify
from campanile.agent_identity_v2 import classify_commit, parse_coauthor
from campanile.replay import GIT_PINS, replay
from campanile.survival import age_deciles, km_curve, mh_rate_ratio

# The v1 series has no module constant anywhere (agent_identity.py's own
# docstring: "v1 has no such module constant" — D6 names it in prose
# only). Named here, once, so cli.py/lines.py never hand-type the string.
EPOCH_V1_AUTHOR = "identity_v1_author"

_SEP1, _SEP2 = "\x01", "\x02"  # pilot's own separator convention


# ---------------------------------------------------------------------------
# Collection
# ---------------------------------------------------------------------------

@dataclass
class CommitInfo:
    index: int
    sha: str
    date: str                    # ISO-8601, as recorded (replay's Commit.date)
    author: str
    v1_class: str | None         # classify(author, email) — "generative"/"mechanical"/None
    delegated: bool              # v2: author or any co-author reads generative
    trailer_only: bool           # derived: delegated AND v1_class != "generative"
    #   (the Architect ruling on the WS-R1.4 STOP-AND-ASK, 2026-08-25:
    #   "trailer_only = delegated AND author_class != 'generative',
    #   computable from classify_commit's existing fields with no code
    #   change" — v1_class here IS classify_commit's own author_class,
    #   the same predicate, called once.)


@dataclass
class LineObservation:
    path: str | None              # kill event's path; None for a censored
                                  # observation (born count is aggregated
                                  # per commit across files — the SAME
                                  # simplification test_survival.py's own
                                  # _fixture_observations helper already
                                  # makes; path is never used by any D4/D5
                                  # computation, only carried for
                                  # transparency in --json output)
    birth_index: int
    duration_days: float
    event_observed: bool          # True = died; False = censored (alive at pin)
    birth_class: str | None       # v1 class of the birth commit's author
    killer_index: int | None      # None if censored
    killer_class: str | None      # v1 class of the killer commit's author; None if censored


@dataclass
class LineageData:
    observations: list[LineObservation] = field(default_factory=list)
    commits: list[CommitInfo] = field(default_factory=list)   # first-parent order
    pin_date: str = ""                                        # ISO date (YYYY-MM-DD)
    surviving_agent_held: int = 0   # surviving lines whose birth_class == "generative"
    surviving_total: int = 0        # all surviving lines, every cohort


def _load_trailer_info(repo: str, pin: str) -> dict[str, tuple[str | None, list]]:
    """sha -> (author_email, co_authors). `co_authors` is a list of
    (name, email_or_None) tuples, already parsed (agent_identity_v2.
    parse_coauthor). `--no-merges`, per this workstream's own
    instruction — see the module docstring for the merge-commit
    consequence."""
    fmt = (f"%H{_SEP1}%an{_SEP1}%ae{_SEP1}"
           f"%(trailers:key=Co-authored-by,valueonly,separator={_SEP2})")
    out = subprocess.run(
        ["git", *GIT_PINS, "-C", repo, "log", "--no-merges", f"--format={fmt}", pin],
        check=True, capture_output=True,
    ).stdout.decode("utf-8", errors="surrogateescape")

    info: dict[str, tuple] = {}
    stripped = out.rstrip("\n")
    if not stripped:
        return info
    for line in stripped.split("\n"):
        sha, an, ae, trailer_blob = line.split(_SEP1)
        co_authors = [parse_coauthor(t) for t in trailer_blob.split(_SEP2) if t.strip()]
        info[sha] = (ae or None, co_authors)
    return info


def collect(repo: str, pin: str) -> LineageData:
    """Run replay() ONCE; return everything repair/survival need."""
    raw_commits: dict[int, object] = {}
    hunk_events: list[dict] = []

    def on_commit(index, commit, touched, state):
        raw_commits[index] = commit

    def on_hunk(event):
        hunk_events.append(event)

    final_state = replay(repo, pin, on_commit, on_hunk)

    trailer_info = _load_trailer_info(repo, pin)

    commits: list[CommitInfo] = []
    for index in range(len(raw_commits)):
        c = raw_commits[index]
        email, co_authors = trailer_info.get(c.sha, (None, []))
        v1_class = classify(c.author, email)
        v2 = classify_commit(c.author, email, co_authors)
        delegated = v2["delegated"]
        trailer_only = delegated and v1_class != "generative"
        commits.append(CommitInfo(index, c.sha, c.date, c.author,
                                  v1_class, delegated, trailer_only))

    if not commits:
        return LineageData(pin_date="")

    pin_date = commits[-1].date[:10]   # the last first-parent commit IS the pin
    pin_day = _date.fromisoformat(pin_date)

    def day(idx: int) -> _date:
        return _date.fromisoformat(commits[idx].date[:10])

    # born_at / deaths_of: exactly test_survival.py's _fixture_observations
    # pattern (proven precedent), extended to carry path + cohort info.
    born_at: dict[int, int] = {}
    for e in hunk_events:
        if e["born"]:
            born_at[e["commit_index"]] = born_at.get(e["commit_index"], 0) + e["born"]

    deaths_of: dict[int, list[tuple[int, str]]] = {}
    for e in hunk_events:
        for birth_idx in e["killed"]:
            deaths_of.setdefault(birth_idx, []).append((e["commit_index"], e["path"]))

    observations: list[LineObservation] = []
    for birth_idx in sorted(born_at):   # deterministic: ascending birth index
        born = born_at[birth_idx]
        b_day = day(birth_idx)
        b_class = commits[birth_idx].v1_class
        deaths = deaths_of.get(birth_idx, [])
        for killer_idx, path in deaths:
            dur = float((day(killer_idx) - b_day).days)
            k_class = commits[killer_idx].v1_class
            observations.append(LineObservation(
                path, birth_idx, dur, True, b_class, killer_idx, k_class))
        n_censored = born - len(deaths)
        for _ in range(n_censored):
            dur = float((pin_day - b_day).days)
            observations.append(LineObservation(
                None, birth_idx, dur, False, b_class, None, None))

    surviving_total = sum(len(v) for v in final_state.births.values())
    surviving_agent_held = sum(
        1 for v in final_state.births.values() for idx in v
        if commits[idx].v1_class == "generative"
    )

    return LineageData(observations, commits, pin_date,
                       surviving_agent_held, surviving_total)


# ---------------------------------------------------------------------------
# D5 — repair burden: both forms, age-matched, plus the v2 delegated series.
# ---------------------------------------------------------------------------

def _is_agent_held(v1_class: str | None) -> bool:
    """The binary split D5's own vocabulary uses throughout ("agent-held
    vs human-held" — REPAIR_ENRICH/REPAIR_VOLUME never mention a third
    bucket, unlike survival's explicit 3-cohort law). agent-held = v1
    class "generative"; human-held = everything else (None AND
    "mechanical" both count as the human-held/human-authored side of this
    specific binary — D5 never carves mechanical out as its own case).
    Still used for zero_agent/n_agent_held_observations (unaffected by
    the mechanical exclusion below) and for the volume form (untouched —
    the ruling names the headline RATIO specifically; see
    _cohort_key/compute_repair's own comment)."""
    return v1_class == "generative"


def _cohort_key(v1_class: str | None) -> str:
    """generative / mechanical / neither — the same three-way partition
    compute_survival()'s own cohorts use (moved above compute_repair so
    both consumers share one definition, never two drifting copies)."""
    return v1_class if v1_class in ("generative", "mechanical") else "neither"


def compute_repair(data: LineageData) -> dict:
    n_agent_observations = sum(1 for o in data.observations
                               if _is_agent_held(o.birth_class))
    zero_agent = n_agent_observations == 0

    # -- (a) enrichment: age-decile-stratified MH ratio, three-way split ---
    # Architect ruling on the WS-R2.2 STOP-AND-ASK (2026-08-25): the
    # HEADLINE ratio is generative-held vs neither-held (human);
    # mechanical-held lines are a third bucket, excluded from BOTH sides
    # of the ratio AND from the age-decile population it is matched over
    # (a mechanical-held line shifts no one's exposure risk set) —
    # dependabot is neither the delegation story nor the human baseline.
    # Counted and disclosed via REPAIR_MECH_EXCL whenever n > 0;
    # mechanical_excluded is always present in --json regardless (the
    # three-way bases always ship). Scope note (logged, not a STOP-AND-
    # ASK — isolated, no protected file, easily correctable): the ruling's
    # own wording names "the ratio" specifically, so this exclusion is
    # NOT extended to the volume form below, which keeps its pre-ruling
    # "not generative" (agent vs everything else) semantics — mechanical-
    # killed/mechanical-held lines still land on volume's human/non-agent
    # side exactly as before. The D16 fixture cannot distinguish either
    # reading (zero mechanical-class identities anywhere in it — verified
    # against authors_v1_class, not assumed), so this scope choice changes
    # no fixture-exact number; tests/test_repair.py exercises it directly
    # with a hand-built LineageData that DOES carry a mechanical
    # observation.
    ratio_observations = [o for o in data.observations
                          if _cohort_key(o.birth_class) != "mechanical"]
    mech_observations = [o for o in data.observations
                         if _cohort_key(o.birth_class) == "mechanical"]
    n_mech_excluded = len(mech_observations)
    mech_share = (n_mech_excluded / len(data.observations)
                 if data.observations else None)

    durations = [o.duration_days for o in ratio_observations]
    buckets = age_deciles(durations) if durations else []
    strata = [{"decile": d, "deaths_agent": 0, "days_agent": 0.0,
              "deaths_human": 0, "days_human": 0.0} for d in range(10)]
    for obs, b in zip(ratio_observations, buckets):
        s = strata[b]
        if _is_agent_held(obs.birth_class):
            s["days_agent"] += obs.duration_days
            if obs.event_observed:
                s["deaths_agent"] += 1
        else:
            s["days_human"] += obs.duration_days
            if obs.event_observed:
                s["deaths_human"] += 1
    mh_input = [(s["deaths_agent"], s["days_agent"], s["deaths_human"], s["days_human"])
               for s in strata]
    ratio = mh_rate_ratio(mh_input)

    # -- (b) volume: human-commit replacements that hit agent-held lines ---
    human_kills = [o for o in data.observations
                  if o.event_observed and not _is_agent_held(o.killer_class)]
    human_kills_total = len(human_kills)
    human_kills_hit_agent = sum(1 for o in human_kills if _is_agent_held(o.birth_class))
    volume_share = (human_kills_hit_agent / human_kills_total
                   if human_kills_total else None)
    exposure_share = (data.surviving_agent_held / data.surviving_total
                      if data.surviving_total else None)

    # -- v2 series: delegated-commit share, trailer-only share -------------
    n_commits = len(data.commits)
    n_delegated = sum(1 for c in data.commits if c.delegated)
    n_trailer_only = sum(1 for c in data.commits if c.trailer_only)
    delegated_share = n_delegated / n_commits if n_commits else None
    trailer_only_share = n_trailer_only / n_commits if n_commits else None

    return {
        "schema": "campanile-repair/v1",
        "epoch_v1": EPOCH_V1_AUTHOR,
        "epoch_v2": agent_identity_v2.EPOCH,
        "zero_agent": zero_agent,
        "n_observations": len(data.observations),
        "n_agent_held_observations": n_agent_observations,
        "enrichment": {
            "ratio": ratio,
            "strata": strata,
            "mechanical_excluded": {"n": n_mech_excluded, "share": mech_share},
        },
        "volume": {
            "share": volume_share,
            "exposure_share": exposure_share,
            "human_commit_replacements_total": human_kills_total,
            "human_commit_replacements_hit_agent_held": human_kills_hit_agent,
            "surviving_agent_held": data.surviving_agent_held,
            "surviving_total": data.surviving_total,
        },
        "delegated": {
            "n_commits": n_commits,
            "n_delegated": n_delegated,
            "n_trailer_only": n_trailer_only,
            "delegated_share": delegated_share,
            "trailer_only_share": trailer_only_share,
        },
    }


# ---------------------------------------------------------------------------
# D4 — survival: KM curves per v1 birth cohort (generative/mechanical/neither)
# ---------------------------------------------------------------------------

V1_COHORTS = ("generative", "mechanical", "neither")


def _cohort_key(v1_class: str | None) -> str:
    return v1_class if v1_class in ("generative", "mechanical") else "neither"


def compute_survival(data: LineageData) -> dict:
    by_cohort: dict[str, list[tuple[float, bool]]] = {c: [] for c in V1_COHORTS}
    for o in data.observations:
        by_cohort[_cohort_key(o.birth_class)].append((o.duration_days, o.event_observed))

    cohorts: dict[str, dict] = {}
    for c in V1_COHORTS:
        obs = by_cohort[c]
        if not obs:
            cohorts[c] = {"n": 0, "n_events": 0, "n_censored": 0,
                         "median": None, "max_duration": None,
                         "km_times": [], "km_survival": []}
            continue
        km = km_curve(obs)
        cohorts[c] = {
            "n": km["n"], "n_events": km["n_events"],
            "n_censored": km["n_censored"], "median": km["median"],
            "max_duration": max(d for d, _ in obs),
            "km_times": km["times"], "km_survival": km["survival"],
        }

    return {
        "schema": "campanile-survival/v1",
        "epoch": EPOCH_V1_AUTHOR,
        "cohorts": cohorts,
    }
