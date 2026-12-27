"""Clock tower winding ledger: TableModel schema and audit queries."""

import pixeltable as pxt
import pixeltable.functions as pxtf
from udfs import interval_band, winding_check

TableModel = pxt.model_base()


class Towers(TableModel, name='towers'):
    tower_id = pxt.Column(type=pxt.String, primary_key=True)
    name: pxt.String
    town: pxt.String
    time_zone: pxt.String
    interval_days: pxt.Int


class Windings(TableModel, name='windings'):
    winding_id = pxt.Column(type=pxt.String, primary_key=True)
    tower_id: pxt.String
    wound_at: pxt.Timestamp
    turns: pxt.Int
    minutes: pxt.Float
    keeper: pxt.String
    note: pxt.String | None

    wound_day = wound_at.date()
    weekday = wound_at.strftime('%a')
    hour_utc = wound_at.hour
    iso_week = wound_at.isocalendar()
    check = winding_check(turns, minutes)


@pxt.query
def tower_windings(tower_id: str):
    """Windings of one tower, oldest first, with the day and weekday they happened."""
    return (
        Windings.where(Windings.tower_id == tower_id)
        .select(
            Windings.winding_id,
            Windings.wound_at,
            Windings.wound_day,
            Windings.weekday,
            Windings.turns,
            Windings.check,
            Windings.keeper,
        )
        .order_by(Windings.wound_at)
    )


@pxt.query
def keeper_load():
    """Windings and total turns per keeper."""
    return (
        Windings.group_by(Windings.keeper)
        .select(
            keeper=Windings.keeper,
            windings=pxtf.count(Windings.winding_id),
            turns=pxtf.sum(Windings.turns),
        )
        .order_by(Windings.keeper)
    )


@pxt.query
def weekday_counts():
    """How many windings fall on each weekday."""
    return (
        Windings.group_by(Windings.weekday)
        .select(weekday=Windings.weekday, windings=pxtf.count(Windings.winding_id))
        .order_by(Windings.weekday)
    )
