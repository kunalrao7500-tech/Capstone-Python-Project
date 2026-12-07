"""Analytics (Pandas) and CLI behaviour tests."""
import pandas as pd
import pytest

from tracker import analytics
from tracker.cli import run
from tracker.exceptions import StorageError
from tracker.manager import TaskManager


@pytest.fixture
def csv(tmp_path):
    m = TaskManager(tmp_path / "a.csv")
    m.add("A", "Study", "High", "2026-12-05", est_minutes=60, created_date="2026-12-01",
          status="Completed", completed_date="2026-12-04", actual_minutes=90)     # on time
    m.add("B", "Study", "Low", "2026-12-03", est_minutes=30, created_date="2026-12-01",
          status="Completed", completed_date="2026-12-06", actual_minutes=30)     # late
    m.add("C", "Work", "High", "2026-12-02", created_date="2026-12-01")             # overdue open
    m.add("D", "Work", "Medium", "2026-12-20", created_date="2026-12-02", status="In Progress")
    return tmp_path / "a.csv"

def test_metrics_exact_values(csv):
    m = analytics.compute_metrics(analytics.load_dataframe(csv), today="2026-12-07")
    assert m["total_tasks"] == 4 and m["completed"] == 2
    assert m["completion_rate_pct"] == 50.0
    assert m["on_time_rate_pct"] == 50.0
    assert m["overdue_open"] == 1
    assert m["avg_days_to_complete"] == 4.0                     # (3 + 5) / 2
    assert m["estimate_accuracy_pct"] == 125.0                  # (1.5 + 1.0) / 2
    assert m["total_hours_logged"] == 2.0

def test_category_summary(csv):
    c = analytics.category_summary(analytics.load_dataframe(csv)).set_index("category")
    assert c.loc["Study", "completion_rate_pct"] == 100.0 and c.loc["Work", "completion_rate_pct"] == 0.0

def test_charts_created(csv, tmp_path):
    paths = analytics.make_charts(analytics.load_dataframe(csv), tmp_path / "charts")
    assert len(paths) == 5 and all(p.exists() and p.stat().st_size > 5000 for p in paths)

def test_analysis_with_no_completed_tasks(tmp_path):
    m = TaskManager(tmp_path / "n.csv")
    m.add("Only open", "Work", "Low", "2026-12-20", created_date="2026-12-01")
    metrics, insights, charts, _ = analytics.full_report(tmp_path / "n.csv", today="2026-12-07", out_dir=tmp_path / "c")
    assert metrics["completed"] == 0 and metrics["completion_rate_pct"] == 0.0
    assert insights                                              # still produces text

def test_analysis_on_empty_data_raises(tmp_path):
    with pytest.raises(StorageError):
        analytics.load_dataframe(tmp_path / "missing.csv")

def test_single_task_boundary(tmp_path):
    m = TaskManager(tmp_path / "o.csv")
    m.add("One", "Work", "Low", "2026-12-20", created_date="2026-12-01", status="Completed",
          completed_date="2026-12-02", actual_minutes=10, est_minutes=10)
    metrics, *_ = analytics.full_report(tmp_path / "o.csv", today="2026-12-07", out_dir=tmp_path / "c")
    assert metrics["completion_rate_pct"] == 100.0

# ---------------- CLI: errors become messages + exit code 1, never tracebacks ----------------
def test_cli_add_list_roundtrip(tmp_path, capsys):
    f = str(tmp_path / "c.csv")
    assert run(["--file", f, "add", "Write tests", "--category", "Work", "--due", "2099-01-01"]) == 0
    assert run(["--file", f, "list"]) == 0
    assert "Write tests" in capsys.readouterr().out

def test_cli_invalid_input_returns_error_code(tmp_path, capsys):
    f = str(tmp_path / "c.csv")
    assert run(["--file", f, "add", "x", "--category", "Work", "--due", "31-12-2026"]) == 1
    assert "[ERROR]" in capsys.readouterr().err

def test_cli_missing_task(tmp_path, capsys):
    assert run(["--file", str(tmp_path / "c.csv"), "delete", "5"]) == 1
    assert "No task with id 5" in capsys.readouterr().err

def test_interactive_menu_survives_bad_input(tmp_path, monkeypatch, capsys):
    inputs = iter(["banana", "1", "", "Work", "Low", "bad-date", "", "", "4", "abc", "0"])
    monkeypatch.setattr("builtins.input", lambda *_: next(inputs))
    run(["--file", str(tmp_path / "m.csv"), "menu"])
    out = capsys.readouterr().out
    assert "Invalid menu choice" in out and out.count("[ERROR]") >= 2 and "Goodbye" in out

def test_interactive_menu_handles_closed_input(tmp_path, monkeypatch, capsys):
    def boom(*_): raise EOFError
    monkeypatch.setattr("builtins.input", boom)
    run(["--file", str(tmp_path / "m.csv"), "menu"])
    assert "exiting safely" in capsys.readouterr().out
