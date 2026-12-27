"""Clock tower winding ledger: audit trail, time travel, snapshots and recovery."""

from __future__ import annotations

import os
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

import pixeltable as pxt

import app
from udfs import interval_band

TARGET = os.environ.get('PXT_TARGET', 'clocktowers')
UTC = timezone.utc


def path(name: str) -> str:
    return f'{TARGET}/{name}'


def pxt_cli(*args: str) -> subprocess.CompletedProcess[str]:
    exe = str(Path(sys.executable).parent / 'pxt')
    r = subprocess.run([exe, *args], capture_output=True, text=True, check=False)
    print(f'$ pxt {" ".join(args)}  -> exit {r.returncode}')
    out = (r.stdout + r.stderr).strip()
    if out:
        print(out)
    return r


TOWERS = [
    {'tower_id': 'T-BEFFROI', 'name': 'Beffroi', 'town': 'Bruges', 'time_zone': 'Europe/Brussels', 'interval_days': 7},
    {'tower_id': 'T-ZIET', 'name': 'Zytglogge', 'town': 'Bern', 'time_zone': 'Europe/Zurich', 'interval_days': 7},
    {'tower_id': 'T-JOSEPH', 'name': 'Josephskirche', 'town': 'Munich', 'time_zone': 'Europe/Berlin', 'interval_days': 8},
]


def winding(wid: str, tower: str, day: int, hour: int, turns: int, minutes: float, keeper: str, note: str | None = None):
    return {
        'winding_id': wid,
        'tower_id': tower,
        'wound_at': datetime(2026, 12, day, hour, 15, tzinfo=UTC),
        'turns': turns,
        'minutes': minutes,
        'keeper': keeper,
        'note': note,
    }


BATCH_1 = [
    winding('W-001', 'T-BEFFROI', 1, 7, 180, 22.0, 'Lotte'),
    winding('W-002', 'T-ZIET', 1, 9, 210, 25.0, 'Urs'),
    winding('W-003', 'T-JOSEPH', 2, 6, 160, 19.5, 'Lotte'),
    winding('W-004', 'T-BEFFROI', 8, 7, 182, 21.0, 'Lotte'),
    winding('W-005', 'T-ZIET', 8, 9, 208, 26.0, 'Urs'),
    winding('W-006', 'T-JOSEPH', 10, 6, 158, 20.0, 'Mara'),
]

# A keeper's notebook entered twice: one row has a mistyped turn count.
BATCH_BAD = [
    winding('W-007', 'T-BEFFROI', 15, 7, 179, 22.5, 'Mara'),
    winding('W-008', 'T-ZIET', 15, 9, 2100, 24.0, 'Urs', 'typed an extra zero'),
]


def rows_at(version: int | None = None) -> list[dict]:
    t = pxt.get_table(path('windings') + (f':{version}' if version is not None else ''))
    return [dict(r) for r in t.select(t.winding_id, t.turns, t.check).order_by(t.winding_id).collect()]


def show(label: str, rows: list[dict]) -> None:
    print(f'{label}: ' + ', '.join(f"{r['winding_id']}={r['turns']}/{r['check']}" for r in rows))


def seed() -> None:
    towers = pxt.get_table(path('towers'))
    windings = pxt.get_table(path('windings'))
    if towers.count() == 0:
        towers.insert(TOWERS)
    if windings.count() == 0:
        st = windings.insert(BATCH_1)
        print(f'seed inserted {st.row_count_stats.inserted_rows}')
    print(f'towers={towers.count()} windings={windings.count()}')


def audit() -> None:
    windings = pxt.get_table(path('windings'))
    print('history:')
    pxt_cli('history', path('windings'))
    # a @pxt.query call cannot be collected directly in this release, so evaluate the query objects
    for r in pxt.eval_udf(app.keeper_load):
        print('keeper', dict(r))
    for r in pxt.eval_udf(app.weekday_counts):
        print('weekday', dict(r))
    for r in pxt.eval_udf(app.tower_windings, tower_id='T-BEFFROI'):
        print('beffroi', dict(r))
    # local wall-clock time of each winding, in the tower's own time zone
    towers = pxt.get_table(path('towers'))
    local = (
        windings.join(towers, on=windings.tower_id == towers.tower_id)
        .select(windings.winding_id, towers.town, local=windings.wound_at.astimezone(towers.time_zone))
        .order_by(windings.winding_id)
        .collect()
    )
    for r in local:
        print('local', r['winding_id'], r['town'], r['local'].isoformat())


def mistake() -> None:
    windings = pxt.get_table(path('windings'))
    before = windings.get_metadata()['version'] if 'version' in windings.get_metadata() else None
    have = {r['winding_id'] for r in windings.select(windings.winding_id).collect()}
    todo = [r for r in BATCH_BAD if r['winding_id'] not in have]
    if not todo:
        print('bad batch already applied')
        pxt_cli('errors', path('windings'))
        show('current', rows_at())
        return
    st = windings.insert(todo, on_error='ignore')
    print(f'bad batch: inserted={st.row_count_stats.inserted_rows} exceptions={st.num_excs} (version before={before})')
    pxt_cli('errors', path('windings'))
    show('current', rows_at())


def timetravel() -> None:
    hist = pxt_cli('history', path('windings'), '--json')
    show('latest', rows_at())
    for v in range(0, 6):
        try:
            show(f'version {v}', rows_at(v))
        except Exception as e:  # noqa: BLE001
            print(f'version {v}: {type(e).__name__}: {str(e)[:160]}')
            break


def snapshot() -> None:
    windings = pxt.get_table(path('windings'))
    snap = pxt.create_snapshot(path('windings_clean'), windings.where(windings.check == 'ok'), if_exists='ignore')
    print(f'snapshot windings_clean rows={snap.count()}')


def recover() -> None:
    pxt_cli('revert', path('windings'), '-n')
    r = pxt_cli('revert', path('windings'), '-f')
    show('after revert', rows_at())
    pxt_cli('history', path('windings'), '-n', '4')


def intervals() -> None:
    """Days between consecutive windings of a tower, from the timestamp difference."""
    windings = pxt.get_table(path('windings'))
    rows = windings.select(windings.winding_id, windings.tower_id, windings.wound_at).order_by(
        windings.tower_id, windings.wound_at
    ).collect()
    prev: dict[str, datetime] = {}
    for r in rows:
        p = prev.get(r['tower_id'])
        days = None if p is None else (r['wound_at'] - p).total_seconds() / 86400
        print('interval', r['winding_id'], r['tower_id'], None if days is None else round(days, 2), pxt.eval_udf(interval_band, days=days))
        prev[r['tower_id']] = r['wound_at']


def restart() -> None:
    pxt_cli('daemon', 'restart')
    show('after daemon restart', rows_at())


COMMANDS = {
    'seed': seed,
    'audit': audit,
    'mistake': mistake,
    'timetravel': timetravel,
    'snapshot': snapshot,
    'recover': recover,
    'intervals': intervals,
    'restart': restart,
}


def main() -> None:
    app.TableModel.bind_all(TARGET)
    names = sys.argv[1:] or ['seed', 'audit']
    for n in names:
        print(f'\n=== {n} (target {TARGET}) ===')
        COMMANDS[n]()


if __name__ == '__main__':
    main()
