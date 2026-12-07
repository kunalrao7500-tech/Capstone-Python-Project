"""Deterministic sample-data generator (seeded) - produces realistic records for the demo."""
import random
from datetime import date, timedelta

from .config import DATE_FMT
from .manager import TaskManager

TEMPLATES = {
    "Study": ["Revise {} notes", "Practice {} problems", "Read chapter on {}", "Finish {} assignment"],
    "Work": ["Prepare {} report", "Review {} pull request", "Update {} dashboard", "Plan {} meeting"],
    "Personal": ["Book {} appointment", "Organise {}", "Call about {}", "Plan {} trip"],
    "Health": ["{} workout", "Meal prep for {}", "Book {} check-up", "Morning {} routine"],
    "Finance": ["Pay {} bill", "Track {} expenses", "Review {} budget", "File {} documents"],
    "Other": ["Sort {} items", "Research {}", "Fix {} issue", "Write {} summary"],
}
TOPICS = ["Python", "statistics", "SQL", "weekly", "monthly", "client", "gym", "tax", "electricity",
          "passport", "project", "laptop", "yoga", "insurance", "algorithms", "data", "travel", "home"]
WEEKDAY_BIAS = [0.17, 0.21, 0.21, 0.19, 0.12, 0.06, 0.04]   # Mon..Sun completion likelihood


def generate(path, n=72, seed=42, start=date(2026, 9, 14), today=date(2026, 12, 7)):
    rng = random.Random(seed)
    mgr = TaskManager(path)
    mgr.tasks = []
    span = (today - start).days
    for _ in range(n):
        category = rng.choices(list(TEMPLATES), weights=[26, 24, 14, 12, 12, 12])[0]
        title = rng.choice(TEMPLATES[category]).format(rng.choice(TOPICS))
        priority = rng.choices(["Low", "Medium", "High", "Critical"], weights=[20, 40, 28, 12])[0]
        created = start + timedelta(days=rng.randint(0, span - 1))
        due = created + timedelta(days=rng.randint(1, 14))
        est = rng.choice([15, 30, 45, 60, 90, 120, 180])
        # completion probability: grows with time since creation, lower for Low priority
        age = (today - created).days
        p_done = min(0.92, 0.35 + age / 60) * (0.85 if priority == "Low" else 1.0)
        status, completed, actual = "Pending", "", ""
        if rng.random() < p_done:
            status = "Completed"
            # choose completion day biased toward productive weekdays
            for _try in range(10):
                lag = max(0, int(rng.gauss((due - created).days * 0.9, 3)))
                cand = created + timedelta(days=lag)
                if rng.random() < WEEKDAY_BIAS[cand.weekday()] * 4 or _try == 9:
                    break
            completed_d = min(cand, today)
            completed = completed_d.strftime(DATE_FMT)
            actual = max(5, int(est * rng.uniform(0.7, 1.6)))
        elif rng.random() < 0.3:
            status = "In Progress"
        mgr.add(title, category, priority, due.strftime(DATE_FMT),
                description=f"Sample task #{len(mgr.tasks) + 1} ({category.lower()})",
                est_minutes=est, created_date=created.strftime(DATE_FMT), status=status,
                completed_date=completed, actual_minutes=actual)
    return mgr
