<!-- pixeltable-example-app: 20261227-clock-tower-winding -->
# clock tower winding audit trail built with Pixeltable

![clock tower winding audit trail built with Pixeltable](.github/social-preview.png)

[![Open in GitHub Codespaces](https://github.com/codespaces/badge.svg)](https://codespaces.new/pierrebrunelle/pixeltable-clock-tower-winding?quickstart=1)
[![Built with Pixeltable](https://img.shields.io/badge/built%20with-Pixeltable-5b4bff)](https://pixeltable.com)
[![PyPI - pixeltable](https://img.shields.io/pypi/v/pixeltable?label=pixeltable)](https://pypi.org/project/pixeltable/)
[![GitHub stars](https://img.shields.io/github/stars/pixeltable/pixeltable?style=social)](https://github.com/pixeltable/pixeltable)
[![License: Apache-2.0](https://img.shields.io/badge/license-Apache--2.0-blue)](LICENSE)

Three clock towers are wound about once a week, and each visit records the time, the turns of the crank and the keeper. Every insert and update becomes a table version, so pxt history shows the timeline and get_table('windings:N') reads the rows as they were at version N. A notebook page entered twice brings in a turn count with an extra zero; the check column keeps the error on that row, and pxt revert takes the table back to the version before the bad batch. A snapshot of the clean rows stays frozen while the table changes. Timestamp methods give the day, the weekday, the ISO week and the local wall-clock time in each tower's own time zone. The recovery steps also restart the local daemon and show that the rows are still there. No HTTP server and no API key.

[Pixeltable](https://pixeltable.com) is open-source, Python-native **multimodal AI data infrastructure**: tables, incremental computed columns, UDFs, indexes and serving in one library, running locally or on Pixeltable Cloud.

> ⭐ **Like this example?** Star [pixeltable/pixeltable](https://github.com/pixeltable/pixeltable) on GitHub. It helps other developers find it.

## What this example shows

- **Incremental computed columns** powered by plain Python UDFs (`@pxt.udf`)
- **Importable UDF module**: UDFs live in `udfs.py`; tables and queries live in `app.py` (Pixeltable resolves UDFs by module path)
- **`pixeltable.toml`** declares a local database and a **Pixeltable Cloud** database, so the same code deploys with `pxt db update`



## What's inside

| File | What it is |
|------|------------|
| `.devcontainer/devcontainer.json` | GitHub Codespaces / Dev Container config: Python 3.12, installs `requirements.txt` |
| `.github/social-preview.png` | Social preview image (1280x640) |
| `CITATION.cff` | Citation metadata (authors, license, release date, keywords) |
| `app.py` | Tables declared as Python classes and `@pxt.query` functions |
| `pixeltable.toml` | Project config: the local database plus a Pixeltable Cloud database (sizing, deploy excludes) |
| `run.py` | Clock tower winding ledger: audit trail, time travel, snapshots and recovery |
| `udfs.py` | Pixeltable UDFs (`@pxt.udf`) in their own importable module, imported by `app.py` |
| `requirements.txt` / `pyproject.toml` | Dependencies (`pixeltable>=0.7.27`) |

**Tables**

| Table | Stored columns | Computed columns |
|-------|---------|------------------|
| `towers` | `tower_id`, `name`, `town`, `time_zone`, `interval_days` | - |
| `windings` | `winding_id`, `tower_id`, `wound_at`, `turns`, `minutes`, `keeper`, `note` | `wound_day`, `weekday`, `iso_week`, `check` |

## Run in your browser (GitHub Codespaces)

[![Open in GitHub Codespaces](https://github.com/codespaces/badge.svg)](https://codespaces.new/pierrebrunelle/pixeltable-clock-tower-winding?quickstart=1)

1. Click **Open in GitHub Codespaces** above (or [this link](https://codespaces.new/pierrebrunelle/pixeltable-clock-tower-winding?quickstart=1)). The dev container installs Python 3.12 and `pixeltable>=0.7.27` from `requirements.txt`.
2. In the codespace terminal, create the tables, seed them and run the app:

   ```bash
   pxt schema update app.py clocktowers
   pxt schema check app.py                 # validate the TableModel schema and UDF imports
   pxt schema update app.py clocktowers    # create clocktowers/towers and clocktowers/windings
   python run.py seed audit                # load the ledger, show history, keepers, weekdays and local times
   python run.py snapshot                  # freeze the clean rows as clocktowers/windings_clean
   python run.py mistake                   # a bad batch: one turn count has an extra zero
   python run.py timetravel                # read the rows at each earlier version
   python run.py intervals                 # days between windings of the same tower
   python run.py recover                   # revert the bad batch
   python run.py restart                   # restart the daemon and check the rows
   pxt history clocktowers/windings        # the version timeline
   ```


## Quickstart

Requires Python 3.11+ and `pixeltable>=0.7.27`.

```bash
git clone https://github.com/pierrebrunelle/pixeltable-clock-tower-winding.git
cd pixeltable-clock-tower-winding
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt

# Create the tables in a local catalog directory named `clocktowers`
pxt schema update app.py clocktowers

pxt schema check app.py                 # validate the TableModel schema and UDF imports
pxt schema update app.py clocktowers    # create clocktowers/towers and clocktowers/windings
python run.py seed audit                # load the ledger, show history, keepers, weekdays and local times
python run.py snapshot                  # freeze the clean rows as clocktowers/windings_clean
python run.py mistake                   # a bad batch: one turn count has an extra zero
python run.py timetravel                # read the rows at each earlier version
python run.py intervals                 # days between windings of the same tower
python run.py recover                   # revert the bad batch
python run.py restart                   # restart the daemon and check the rows
pxt history clocktowers/windings        # the version timeline
```

## Deploy to Pixeltable Cloud

The same `app.py` runs on [Pixeltable Cloud](https://pixeltable.com). Sign in (or get a free trial database with `pxt new`), point the second database entry in `pixeltable.toml` at your own database, then deploy:

```bash
pxt login                       # or: export PIXELTABLE_API_KEY=<your-api-key>
# edit pixeltable.toml: name = 'pxt://<your-org>:<your-db>'
pxt db update pxt://<your-org>:<your-db>                 # build the image and upload the project
pxt schema update app.py pxt://<your-org>:<your-db>       # create the tables at the database root (no per-app folder)
```

Keep keys in environment variables or `pxt secret set`, never in code.

## Code walkthrough

**1. Business logic is plain Python, in `udfs.py`.** A `@pxt.udf` function can be used as a column expression. Pixeltable records UDFs by module path (`udfs.winding_check`), so they live in their own importable module rather than inline in the app: the daemon, serving workers and Pixeltable Cloud import it again by that path.

```python
# udfs.py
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
```

**2. Tables are Python classes (`app.py`).** Annotated attributes are stored columns; attributes assigned an expression are **computed columns** (`wound_day`, `weekday`, `iso_week`, `check`), evaluated incrementally on every insert or update and recomputed when their inputs change.

```python
# app.py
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
```

**3. Queries are functions (`app.py`).** `@pxt.query` wraps a Pixeltable query so it can be called from Python or exposed as a route:

```python
# app.py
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
```

## Learn more

- 🌐 Website: https://pixeltable.com
- 📚 Docs: https://docs.pixeltable.com
- 💻 Source: https://github.com/pixeltable/pixeltable (⭐ star it if Pixeltable is useful to you)
- 📦 PyPI: https://pypi.org/project/pixeltable/
- 🧩 More example apps: https://pierrebrunelle.github.io/awesome-pixeltable-apps/

**[More Pixeltable example apps →](https://pierrebrunelle.github.io/awesome-pixeltable-apps/)**

---

<sub>Built as part of a daily series of Pixeltable example apps · Pixeltable 0.7.27 · Python, incremental computed columns · Licensed under Apache-2.0.</sub>
