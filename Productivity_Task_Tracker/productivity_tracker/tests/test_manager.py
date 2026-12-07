"""CRUD, search, ranking and persistence tests (each test uses its own temp CSV)."""
from datetime import date

import pytest

from tracker.exceptions import StorageError, TaskNotFoundError, ValidationError
from tracker.manager import TaskManager
from tracker import storage


@pytest.fixture
def mgr(tmp_path):
    m = TaskManager(tmp_path / "t.csv")
    m.add("Finish Python assignment", "Study", "High", "2026-12-10", "pandas part", 90, created_date="2026-12-01")
    m.add("Pay electricity bill", "Finance", "Low", "2026-12-20", "", 10, created_date="2026-12-01")
    return m


def test_add_assigns_incrementing_ids_and_saves(mgr, tmp_path):
    t = mgr.add("Gym", "Health", "Medium", "2026-12-15", created_date="2026-12-02")
    assert t["id"] == "3"
    assert len(TaskManager(tmp_path / "t.csv").tasks) == 3          # persisted

def test_add_invalid_does_not_change_data(mgr):
    with pytest.raises(ValidationError):
        mgr.add("", "Study", "High", "2026-12-10")
    with pytest.raises(ValidationError):
        mgr.add("x", "Nope", "High", "2026-12-10")
    with pytest.raises(ValidationError):
        mgr.add("x", "Study", "High", "2026-12-10", created_date="2026-12-11")   # due < created
    assert len(mgr.tasks) == 2

def test_update_valid_and_persisted(mgr, tmp_path):
    mgr.update(1, priority="critical", due_date="2026-12-12")
    again = TaskManager(tmp_path / "t.csv").get(1)
    assert again["priority"] == "Critical" and again["due_date"] == "2026-12-12"

def test_update_is_atomic_on_invalid(mgr):
    before = dict(mgr.get(1))
    with pytest.raises(ValidationError):
        mgr.update(1, title="New title", priority="Bogus")
    assert mgr.get(1) == before                                   # nothing half-applied

def test_update_unknown_field_and_missing_task(mgr):
    with pytest.raises(ValidationError):
        mgr.update(1, colour="red")
    with pytest.raises(TaskNotFoundError):
        mgr.update(99, title="x")

def test_complete_sets_date_and_minutes(mgr):
    t = mgr.complete(1, actual_minutes=75, completed_date="2026-12-05")
    assert t["status"] == "Completed" and t["completed_date"] == "2026-12-05" and t["actual_minutes"] == "75"

def test_reopening_clears_completed_date(mgr):
    mgr.complete(1, completed_date="2026-12-05")
    assert mgr.update(1, status="Pending")["completed_date"] == ""

def test_completed_before_created_rejected(mgr):
    with pytest.raises(ValidationError):
        mgr.complete(1, completed_date="2026-11-01")

def test_delete_and_missing(mgr):
    mgr.delete(2)
    assert [t["id"] for t in mgr.tasks] == ["1"]
    with pytest.raises(TaskNotFoundError):
        mgr.delete(2)
    with pytest.raises(ValidationError):
        mgr.delete("abc")

def test_ids_not_reused_after_delete_of_last(mgr):
    mgr.delete(1)
    assert mgr.add("New", "Work", "Low", "2026-12-30", created_date="2026-12-02")["id"] == "3"

def test_search_keyword_and_filters(mgr):
    assert [t["id"] for t in mgr.search("PYTHON")] == ["1"]
    assert [t["id"] for t in mgr.search(category="finance")] == ["2"]
    assert mgr.search("python", category="Finance") == []
    assert mgr.search("zzz") == []
    with pytest.raises(ValidationError):
        mgr.search(category="Hobby")

def test_sorting(mgr):
    assert [t["id"] for t in mgr.list_sorted("priority")] == ["1", "2"]
    with pytest.raises(ValidationError):
        mgr.list_sorted("colour")

def test_urgency_score_rules(mgr):
    t = mgr.get(1)                                             # High (30), due 2026-12-10
    s = lambda d: TaskManager.urgency_score(t, today=d)
    assert s(date(2026, 12, 1)) == 30          # 9 days left
    assert s(date(2026, 12, 3)) == 35          # 7 days left  (boundary)
    assert s(date(2026, 12, 7)) == 40          # 3 days left  (boundary)
    assert s(date(2026, 12, 10)) == 50         # due today
    assert s(date(2026, 12, 11)) == 60         # overdue

def test_next_up_excludes_completed_and_orders(mgr):
    mgr.complete(2, completed_date="2026-12-03")
    ranked = mgr.next_up(today=date(2026, 12, 9))
    assert [t["id"] for t, _ in ranked] == ["1"]

def test_overdue(mgr):
    assert [t["id"] for t in mgr.overdue(today=date(2026, 12, 11))] == ["1"]

# ---------- storage / file errors ----------
def test_missing_file_is_empty_database(tmp_path):
    assert TaskManager(tmp_path / "nope.csv").tasks == []

def test_corrupt_header_raises_storage_error(tmp_path):
    p = tmp_path / "bad.csv"
    p.write_text("foo,bar\n1,2\n")
    with pytest.raises(StorageError):
        TaskManager(p)

def test_empty_file_ok(tmp_path):
    p = tmp_path / "e.csv"; p.write_text("")
    assert TaskManager(p).tasks == []

def test_binary_garbage_raises_storage_error(tmp_path):
    p = tmp_path / "g.csv"; p.write_bytes(b"\xff\xfe\x00\x81\x82")
    with pytest.raises(StorageError):
        TaskManager(p)

def test_unwritable_location_raises_storage_error(tmp_path):
    blocker = tmp_path / "file"; blocker.write_text("x")
    with pytest.raises(StorageError):
        storage.save_csv(blocker / "sub" / "t.csv", [])

def test_json_roundtrip_and_bad_json(tmp_path, mgr):
    storage.export_json(tmp_path / "o.json", mgr.tasks)
    assert storage.import_json(tmp_path / "o.json") == mgr.tasks
    (tmp_path / "bad.json").write_text("{not json")
    with pytest.raises(StorageError):
        storage.import_json(tmp_path / "bad.json")
    (tmp_path / "obj.json").write_text("{}")
    with pytest.raises(StorageError):
        storage.import_json(tmp_path / "obj.json")

def test_special_characters_roundtrip(tmp_path):
    m = TaskManager(tmp_path / "s.csv")
    m.add('Buy "milk", eggs\nand bread', "Personal", "Low", "2026-12-30", "तेज़, comma", created_date="2026-12-01")
    assert TaskManager(tmp_path / "s.csv").tasks[0]["description"] == "तेज़, comma"
