"""Valid / invalid / boundary tests for input validation."""
import pytest

from tracker import validators as v
from tracker.config import DESC_MAX, MINUTES_MAX, TITLE_MAX
from tracker.exceptions import ValidationError


# ---- valid ----
def test_title_valid_and_whitespace_normalised():
    assert v.validate_title("  Write   report ") == "Write report"

@pytest.mark.parametrize("raw,expected", [("study", "Study"), ("WORK", "Work"), (" health ", "Health")])
def test_category_case_insensitive(raw, expected):
    assert v.validate_category(raw) == expected

def test_date_valid():
    assert v.validate_date("2026-12-07") == "2026-12-07"

# ---- invalid ----
@pytest.mark.parametrize("bad", ["", "   ", None])
def test_title_empty_rejected(bad):
    with pytest.raises(ValidationError):
        v.validate_title(bad)

@pytest.mark.parametrize("bad", ["2026-02-30", "07/12/2026", "tomorrow", "2026-13-01", "2026-1-1x"])
def test_date_invalid_rejected(bad):
    with pytest.raises(ValidationError):
        v.validate_date(bad)

@pytest.mark.parametrize("bad", ["abc", "-5", "12.5", "1441"])
def test_minutes_invalid_rejected(bad):
    with pytest.raises(ValidationError):
        v.validate_minutes(bad)

def test_category_priority_status_invalid():
    for fn, bad in [(v.validate_category, "Hobby"), (v.validate_priority, "Urgent"), (v.validate_status, "Done")]:
        with pytest.raises(ValidationError):
            fn(bad)

@pytest.mark.parametrize("bad", ["0", "-1", "x", "1.5"])
def test_task_id_invalid(bad):
    with pytest.raises(ValidationError):
        v.validate_task_id(bad)

# ---- boundary ----
def test_title_length_boundary():
    assert len(v.validate_title("a" * TITLE_MAX)) == TITLE_MAX
    with pytest.raises(ValidationError):
        v.validate_title("a" * (TITLE_MAX + 1))

def test_description_length_boundary():
    v.validate_description("d" * DESC_MAX)
    with pytest.raises(ValidationError):
        v.validate_description("d" * (DESC_MAX + 1))

def test_minutes_boundaries():
    assert v.validate_minutes("0") == 0
    assert v.validate_minutes(str(MINUTES_MAX)) == MINUTES_MAX
    assert v.validate_minutes("") == ""

def test_leap_day_boundary():
    assert v.validate_date("2028-02-29") == "2028-02-29"
    with pytest.raises(ValidationError):
        v.validate_date("2027-02-29")

def test_due_before_created_rejected_same_day_ok():
    v.check_date_order("2026-12-01", "2026-12-01")
    with pytest.raises(ValidationError):
        v.check_date_order("2026-12-02", "2026-12-01")
