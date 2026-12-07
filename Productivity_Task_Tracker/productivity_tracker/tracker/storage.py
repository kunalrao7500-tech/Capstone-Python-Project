"""CSV / JSON persistence. Writes are atomic so a crash cannot leave a half-written file."""
import csv
import json
import os
import tempfile
from pathlib import Path

from .config import FIELDS
from .exceptions import StorageError


def load_csv(path):
    """Return a list of task dicts. A missing file is treated as an empty database."""
    path = Path(path)
    if not path.exists():
        return []
    try:
        with open(path, newline="", encoding="utf-8") as fh:
            reader = csv.DictReader(fh)
            if reader.fieldnames is None:
                return []
            missing = [f for f in FIELDS if f not in reader.fieldnames]
            if missing:
                raise StorageError(f"{path.name} is missing required columns: {', '.join(missing)}")
            return [{f: (row.get(f) or "").strip() for f in FIELDS} for row in reader]
    except (OSError, UnicodeDecodeError, csv.Error) as exc:
        raise StorageError(f"Could not read {path}: {exc}") from exc


def save_csv(path, tasks):
    """Atomically write tasks to CSV (temp file + rename)."""
    path = Path(path)
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        fd, tmp = tempfile.mkstemp(dir=path.parent, suffix=".tmp")
        with os.fdopen(fd, "w", newline="", encoding="utf-8") as fh:
            writer = csv.DictWriter(fh, fieldnames=FIELDS)
            writer.writeheader()
            for task in tasks:
                writer.writerow({f: task.get(f, "") for f in FIELDS})
        os.replace(tmp, path)
    except OSError as exc:
        raise StorageError(f"Could not write {path}: {exc}") from exc


def export_json(path, tasks):
    path = Path(path)
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        with open(path, "w", encoding="utf-8") as fh:
            json.dump(tasks, fh, indent=2)
    except OSError as exc:
        raise StorageError(f"Could not write {path}: {exc}") from exc


def import_json(path):
    try:
        with open(path, encoding="utf-8") as fh:
            data = json.load(fh)
    except (OSError, json.JSONDecodeError) as exc:
        raise StorageError(f"Could not read JSON {path}: {exc}") from exc
    if not isinstance(data, list):
        raise StorageError("JSON file must contain a list of task objects.")
    return data
