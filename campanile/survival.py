"""survival — hand-rolled Kaplan-Meier and matched-cohort math (D4, D5).

Pure math over ABSTRACT inputs: nothing here imports `campanile.replay` or
any other campanile module, touches a repository, the clock, or a random
source (law 10/11 — determinism, zero runtime deps). Every function takes
plain numbers/tuples in and returns plain dicts/lists/numbers out; a caller
(a test, a future renderer) is responsible for turning replay events into
the `(duration_days, event_observed)` shape `km_curve` expects.

Kaplan-Meier (D4): naive means over dead-only lines are survivorship-biased
— a line still alive at the observation pin isn't "not yet measured", it is
information (D4: "alive lines shift the curve, never vanish"). Every
observation, censored or not, counts in every risk set up to its own time.

Tie convention (stated once, load-bearing): at a time t where both a death
and a censoring could coincide, deaths are processed before censorings —
concretely, the at-risk count at t includes every observation whose
duration is >= t, censored-at-t ones included, so they are still "at risk"
for the t computation and only leave the risk set for times after t. This
is the standard KM convention and the one the mandatory unit test below is
computed under.

The `times`/`survival` arrays below carry EVENT times only (times where at
least one death occurred) — S(t) is a step function that only drops at
deaths, so a pure-censoring time changes no output and is not a row. Where
the median (smallest event time with S(t) <= 0.5) is never reached, this
module returns `median: None` — rendering that as "not reached at N days
observed" is a later, R2 concern (D4: never extrapolate); this module never
guesses forward.
"""
from __future__ import annotations

import bisect
from collections import Counter


def km_curve(observations):
    """Kaplan-Meier survival curve with right-censoring.

    observations: iterable of (duration_days: float, event_observed: bool).
    event_observed=False means censored (alive/unresolved at the pin).

    Returns {"times": [...], "survival": [...], "n": int, "n_events": int,
    "n_censored": int, "median": float | None}. survival[i] is S(times[i])
    — the product-limit estimate immediately after processing every death
    at times[i], including any tied at the same time.
    """
    obs = list(observations)
    n = len(obs)
    n_events = sum(1 for _, observed in obs if observed)
    n_censored = n - n_events

    durations_sorted = sorted(d for d, _ in obs)
    death_counts = Counter(d for d, observed in obs if observed)

    times: list[float] = []
    survival: list[float] = []
    s = 1.0
    median = None

    for t in sorted(death_counts):
        # at_risk = count of observations whose duration is >= t. Since
        # durations_sorted is ascending, that's n minus how many fall
        # strictly before t — bisect_left finds exactly that split point
        # (durations equal to t, censored or not, stay counted as at-risk
        # here, which is the tie convention above).
        at_risk = n - bisect.bisect_left(durations_sorted, t)
        deaths = death_counts[t]
        s *= 1 - deaths / at_risk
        times.append(t)
        survival.append(s)
        if median is None and s <= 0.5:
            median = t

    return {
        "times": times,
        "survival": survival,
        "n": n,
        "n_events": n_events,
        "n_censored": n_censored,
        "median": median,
    }


def mh_rate_ratio(strata):
    """Mantel-Haenszel rate ratio across age (or other) strata.

    strata: iterable of (d_a, days_a, d_h, days_h) — deaths and line-days
    for cohort A (agent-held) and H (human-held) within one stratum.

    MH = sum(d_a * days_h / days_t) / sum(d_h * days_a / days_t), summed
    over strata with days_t = days_a + days_h > 0 (a stratum with zero
    total line-days is skipped — it carries no information). Returns None
    if the summed denominator is 0 (no comparable exposure anywhere).
    """
    num = 0.0
    den = 0.0
    for d_a, days_a, d_h, days_h in strata:
        days_t = days_a + days_h
        if days_t == 0:
            continue
        num += d_a * days_h / days_t
        den += d_h * days_a / days_t
    if den == 0:
        return None
    return num / den


def age_deciles(ages):
    """Deterministic decile bucket index (0..9) per item, by rank.

    ages: list of nonnegative floats. Ties are broken by stable input
    order (the earlier item in `ages` ranks first). Bucket sizes are as
    equal as possible: len(ages) // 10 each, with the first
    len(ages) % 10 buckets getting one extra item — so buckets never
    differ in size by more than one, and the imbalance always lands on
    the low (youngest-age) end.

    Returns a list the same length as `ages`: result[i] is the bucket
    index of ages[i].
    """
    ages = list(ages)
    n = len(ages)
    order = sorted(range(n), key=lambda i: ages[i])  # stable: ties keep input order

    base, extra = divmod(n, 10)
    boundaries = []
    cumulative = 0
    for bucket in range(10):
        cumulative += base + (1 if bucket < extra else 0)
        boundaries.append(cumulative)

    result = [0] * n
    for rank, original_index in enumerate(order):
        result[original_index] = bisect.bisect_right(boundaries, rank)
    return result
