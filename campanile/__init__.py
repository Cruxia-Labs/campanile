"""campanile — replay a repository's git history; report its custody structure.

The instrument reads only the STRUCTURE of recorded diffs (hunk arithmetic,
paths, author strings — content lines are consumed by count, never inspected)
and reports which author strings held which file classes, and when that
structure shifted. Verification is offline, deterministic, and model-free;
every claim in this package resolves to a runnable check in tests/.

    campanile replay xz          # the calibration case, offline, from the
                                 # shipped structural fixture
    campanile scan [PATH]        # your own repository's custody vector
    campanile verify PATH        # a receipt, vector, or fixture manifest

What a custody inversion is — and is not — travels as SCHEMA in every event
object (vector.py): structural measurement, never an accusation.
"""


# WS-R2.2 note: this constant had zero importers anywhere in the shipped
# package or test suite (grepped) and had drifted from pyproject.toml's
# version = "1.1.0" (this file said "1.0.0.dev0"). EPOCH_FOOTER's
# {version} slot is the first consumer, so the drift stops being inert —
# corrected to match pyproject.toml's CURRENT value, not bumped ahead of
# it. The 1.1.0 -> 1.2.0 bump belongs to WS-R2.5 (release hygiene), when
# pyproject.toml itself moves.
#
# WS-R2.5 note: that bump. Both this constant and pyproject.toml's
# version move to 1.2.0 together, kept equal per law 4 / the R2.2 note
# above — this is still the only consumer of this constant.
__version__ = "1.2.0"
