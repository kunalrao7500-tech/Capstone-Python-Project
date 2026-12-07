# Productivity & Task Tracker

A single Python application for task management and productivity analysis:
CSV-backed CRUD + search, a Pandas analytics engine, five Matplotlib charts, strict input
validation, and a 60-case automated test suite.

## Quick start
```bash
pip install -r requirements.txt        # pandas, matplotlib, pytest
python main.py demo                    # generates 72 sample tasks -> data/tasks.csv, prints analysis, saves charts
python main.py                         # interactive menu (default)
python -m pytest -v                    # run the tests
python scripts/generate_evidence.py    # re-create output traces + screenshots
```
Requires Python 3.9+ (developed on 3.13).

## Commands
| Command | Example |
|---|---|
| Add | `python main.py add "Finish report" --category Work --priority High --due 2026-12-15 --est 90` |
| Update | `python main.py update 5 priority Critical` (fields: title, description, category, priority, status, due_date, completed_date, est_minutes, actual_minutes) |
| Complete | `python main.py complete 5 --actual 80` |
| Delete | `python main.py delete 5` |
| Search | `python main.py search python --category Study --status Pending` |
| List | `python main.py list --sort priority` (id / due / priority / category) |
| Next up | `python main.py next` (urgency-ranked open tasks) |
| Analyze | `python main.py analyze` (metrics, insights, charts) |
| Other file | `python main.py --file other.csv list` |

Invalid input never crashes the program: a clear `[ERROR]` message is shown (exit code 1 for commands, menu continues in interactive mode).

## Project layout
```
main.py                 entry point
tracker/
  config.py             fields, categories, priorities, limits, paths
  exceptions.py         ValidationError, TaskNotFoundError, StorageError
  validators.py         all input validation (single source of truth)
  storage.py            atomic CSV save/load, JSON export/import
  manager.py            TaskManager: add/update/delete/complete/search/sort/urgency
  analytics.py          Pandas metrics, summaries, insights, 5 charts
  sample_data.py        seeded synthetic data generator
  cli.py                interactive menu + argparse sub-commands
tests/                  60 pytest cases (valid / invalid / boundary / file errors / analytics / CLI)
data/tasks.csv          sample records (72 synthetic tasks)
outputs/charts/         5 PNG charts
outputs/traces/         text traces of real runs (incl. full pytest log)
outputs/screenshots/    terminal screenshots rendered from those traces
docs/                   design plan (Phase 1) and final report
scripts/                evidence + report builders
```

## Data model (CSV columns)
`id, title, description, category, priority, status, created_date, due_date, completed_date, est_minutes, actual_minutes`
Categories: Study, Work, Personal, Health, Finance, Other. Priorities: Low, Medium, High, Critical.
Statuses: Pending, In Progress, Completed. Dates are `YYYY-MM-DD`. See `docs/01_design_plan.md`.

## Note on sample data
`data/tasks.csv` is **synthetic** (seeded random generator, `seed=42`), created to demonstrate the analysis.
Insights in the report describe that sample, not a real person's habits. Replace it with your own tasks by
deleting the file and adding tasks, or point to another file with `--file`.
