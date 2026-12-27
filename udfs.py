"""Pure-Python UDFs for the clock tower winding ledger."""

import pixeltable as pxt

# A tower weight drops a little every day; these are the usual winding intervals.
MIN_TURNS = 40
MAX_TURNS = 400


@pxt.udf
def winding_check(turns: int, minutes: float) -> str:
    """Flag windings that look mistyped or rushed; raises on impossible turn counts."""
    if turns < MIN_TURNS or turns > MAX_TURNS:
        raise ValueError(f'implausible turn count {turns} (expected {MIN_TURNS}-{MAX_TURNS})')
    if minutes <= 0:
        raise ValueError(f'winding took {minutes} minutes')
    pace = turns / minutes
    if pace > 25:
        return 'rushed'
    if pace < 3:
        return 'slow'
    return 'ok'


@pxt.udf
def interval_band(days: float | None) -> str:
    """How long since the previous winding of the same tower."""
    if days is None:
        return 'first'
    if days < 3:
        return 'early'
    if days <= 8.5:
        return 'weekly'
    return 'late'
