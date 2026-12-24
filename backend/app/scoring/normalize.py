"""Turn raw gameplay parameters into 0-100 scores.

Each helper handles one kind of parameter. None in, None out: a missing value is never
turned into a number. All thresholds are design assumptions (see docs/scoring.md), not
validated psychometric norms, and live in scoring/config.py so they can be reviewed.
"""


def _clamp(x, lo=0.0, hi=100.0):
    return max(lo, min(hi, x))


def higher_is_better(x, worst, best):
    """Linear: `worst` -> 0, `best` -> 100."""
    if x is None or best == worst:
        return None
    return _clamp((x - worst) / (best - worst) * 100)


def lower_is_better(x, best, worst):
    """Linear: `best` -> 100, `worst` -> 0 (best < worst)."""
    if x is None or best == worst:
        return None
    return _clamp((worst - x) / (worst - best) * 100)


def ratio_pct(x):
    """A value that is already a percentage 0-100 (accuracy, efficiency, persistence...)."""
    return None if x is None else _clamp(x)


def band(x, zero_lo, full_lo, full_hi, zero_hi):
    """Time-style parameters where neither extreme is ideal.

    Full marks inside [full_lo, full_hi]; falls linearly to 0 at zero_lo (too fast, i.e.
    impulsive) and at zero_hi (too slow). This is how we avoid assuming faster is better.
    """
    if x is None:
        return None
    if full_lo <= x <= full_hi:
        return 100.0
    if x < full_lo:
        return _clamp((x - zero_lo) / (full_lo - zero_lo) * 100)
    return _clamp((zero_hi - x) / (zero_hi - full_hi) * 100)


def rate(numerator, denominator):
    """Safe division for per-move rates; None when there is nothing to divide by."""
    if numerator is None or not denominator:
        return None
    return numerator / denominator
