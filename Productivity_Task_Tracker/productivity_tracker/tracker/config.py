"""Central configuration: allowed values, field list, file locations, priority rules."""
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data"
OUTPUT_DIR = BASE_DIR / "outputs"
CHART_DIR = OUTPUT_DIR / "charts"
DEFAULT_CSV = DATA_DIR / "tasks.csv"

DATE_FMT = "%Y-%m-%d"

# CSV schema (order matters: it is the column order in the file)
FIELDS = [
    "id", "title", "description", "category", "priority", "status",
    "created_date", "due_date", "completed_date", "est_minutes", "actual_minutes",
]

CATEGORIES = ["Study", "Work", "Personal", "Health", "Finance", "Other"]
PRIORITIES = ["Low", "Medium", "High", "Critical"]
STATUSES = ["Pending", "In Progress", "Completed"]

# Priority rule: base weight of each priority level used for the urgency score.
PRIORITY_WEIGHT = {"Low": 1, "Medium": 2, "High": 3, "Critical": 4}

# Limits (boundary values that the validator enforces and the tests probe)
TITLE_MAX = 80
DESC_MAX = 300
MINUTES_MAX = 1440          # a task cannot be logged as longer than one day
