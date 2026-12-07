"""Task management logic: add, update, delete, search, list, complete, urgency ranking."""
from datetime import date, datetime

from . import storage, validators as v
from .config import DATE_FMT, DEFAULT_CSV, PRIORITY_WEIGHT
from .exceptions import TaskNotFoundError, ValidationError


def _to_date(text):
    return datetime.strptime(text, DATE_FMT).date()


class TaskManager:
    def __init__(self, path=DEFAULT_CSV):
        self.path = path
        self.tasks = storage.load_csv(path)

    # ---------- persistence ----------
    def save(self):
        storage.save_csv(self.path, self.tasks)

    # ---------- helpers ----------
    def _next_id(self):
        return max((int(t["id"]) for t in self.tasks), default=0) + 1

    def get(self, task_id):
        task_id = v.validate_task_id(task_id)
        for task in self.tasks:
            if int(task["id"]) == task_id:
                return task
        raise TaskNotFoundError(f"No task with id {task_id}.")

    # ---------- CRUD ----------
    def add(self, title, category, priority, due_date, description="", est_minutes="",
            created_date=None, status="Pending", completed_date="", actual_minutes=""):
        created = v.validate_date(created_date or v.today_str(), "Created date")
        due = v.validate_date(due_date, "Due date")
        status = v.validate_status(status)
        completed = v.validate_date(completed_date, "Completed date", required=False)
        if status == "Completed" and not completed:
            completed = created
        if status != "Completed":
            completed = ""
        v.check_date_order(created, due, completed)
        task = {
            "id": str(self._next_id()),
            "title": v.validate_title(title),
            "description": v.validate_description(description),
            "category": v.validate_category(category),
            "priority": v.validate_priority(priority),
            "status": status,
            "created_date": created,
            "due_date": due,
            "completed_date": completed,
            "est_minutes": v.validate_minutes(est_minutes, "Estimated minutes"),
            "actual_minutes": v.validate_minutes(actual_minutes, "Actual minutes"),
        }
        self.tasks.append({k: str(val) for k, val in task.items()})
        self.save()
        return task

    def update(self, task_id, **changes):
        """Update any subset of fields; every change is validated before anything is applied."""
        task = self.get(task_id)
        allowed = {"title", "description", "category", "priority", "status", "due_date",
                   "completed_date", "est_minutes", "actual_minutes"}
        unknown = set(changes) - allowed
        if unknown:
            raise ValidationError(f"Cannot update field(s): {', '.join(sorted(unknown))}.")
        cleaned = {}
        rules = {
            "title": v.validate_title, "description": v.validate_description,
            "category": v.validate_category, "priority": v.validate_priority,
            "status": v.validate_status,
            "due_date": lambda x: v.validate_date(x, "Due date"),
            "completed_date": lambda x: v.validate_date(x, "Completed date", required=False),
            "est_minutes": lambda x: v.validate_minutes(x, "Estimated minutes"),
            "actual_minutes": lambda x: v.validate_minutes(x, "Actual minutes"),
        }
        for key, value in changes.items():
            cleaned[key] = rules[key](value)
        merged = {**task, **{k: str(val) for k, val in cleaned.items()}}
        if merged["status"] == "Completed" and not merged["completed_date"]:
            merged["completed_date"] = v.today_str()
        if merged["status"] != "Completed":
            merged["completed_date"] = ""
        v.check_date_order(merged["created_date"], merged["due_date"], merged["completed_date"])
        task.update(merged)
        self.save()
        return task

    def complete(self, task_id, actual_minutes="", completed_date=None):
        changes = {"status": "Completed",
                   "completed_date": completed_date or v.today_str()}
        if actual_minutes != "":
            changes["actual_minutes"] = actual_minutes
        return self.update(task_id, **changes)

    def delete(self, task_id):
        task = self.get(task_id)
        self.tasks.remove(task)
        self.save()
        return task

    # ---------- queries ----------
    def search(self, keyword="", category=None, priority=None, status=None):
        """Keyword matches title/description (case-insensitive); filters are AND-ed."""
        keyword = (keyword or "").strip().lower()
        category = v.validate_category(category) if category else None
        priority = v.validate_priority(priority) if priority else None
        status = v.validate_status(status) if status else None
        out = []
        for t in self.tasks:
            if keyword and keyword not in (t["title"] + " " + t["description"]).lower():
                continue
            if category and t["category"] != category:
                continue
            if priority and t["priority"] != priority:
                continue
            if status and t["status"] != status:
                continue
            out.append(t)
        return out

    def list_sorted(self, by="id"):
        keys = {
            "id": lambda t: int(t["id"]),
            "due": lambda t: t["due_date"],
            "priority": lambda t: (-PRIORITY_WEIGHT[t["priority"]], t["due_date"]),
            "category": lambda t: (t["category"], t["due_date"]),
        }
        if by not in keys:
            raise ValidationError(f"Sort key must be one of {', '.join(keys)}.")
        return sorted(self.tasks, key=keys[by])

    # ---------- priority rule ----------
    @staticmethod
    def urgency_score(task, today=None):
        """Priority rule: weight (1-4) x 10 + deadline pressure.
        overdue: +30, due today: +20, within 3 days: +10, within 7 days: +5."""
        today = today or date.today()
        score = PRIORITY_WEIGHT[task["priority"]] * 10
        days_left = (_to_date(task["due_date"]) - today).days
        if days_left < 0:
            score += 30
        elif days_left == 0:
            score += 20
        elif days_left <= 3:
            score += 10
        elif days_left <= 7:
            score += 5
        return score

    def next_up(self, limit=5, today=None):
        open_tasks = [t for t in self.tasks if t["status"] != "Completed"]
        ranked = sorted(open_tasks, key=lambda t: -self.urgency_score(t, today))
        return [(t, self.urgency_score(t, today)) for t in ranked[:limit]]

    def overdue(self, today=None):
        today = today or date.today()
        return [t for t in self.tasks
                if t["status"] != "Completed" and _to_date(t["due_date"]) < today]
