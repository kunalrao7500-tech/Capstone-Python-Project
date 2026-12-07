"""Input validation. Every function returns a cleaned value or raises ValidationError."""
from datetime import date, datetime

from .config import (CATEGORIES, DATE_FMT, DESC_MAX, MINUTES_MAX, PRIORITIES,
                     STATUSES, TITLE_MAX)
from .exceptions import ValidationError


def _match_choice(value, choices, label):
    """Case-insensitive match against a list of allowed values; returns canonical form."""
    text = str(value).strip().lower()
    for choice in choices:
        if choice.lower() == text:
            return choice
    raise ValidationError(f"{label} must be one of {', '.join(choices)} (got '{value}').")


def validate_title(value):
    text = " ".join(str(value or "").split())
    if not text:
        raise ValidationError("Title cannot be empty.")
    if len(text) > TITLE_MAX:
        raise ValidationError(f"Title is too long ({len(text)} > {TITLE_MAX} characters).")
    return text


def validate_description(value):
    text = " ".join(str(value or "").split())
    if len(text) > DESC_MAX:
        raise ValidationError(f"Description is too long ({len(text)} > {DESC_MAX} characters).")
    return text


def validate_category(value):
    return _match_choice(value, CATEGORIES, "Category")


def validate_priority(value):
    return _match_choice(value, PRIORITIES, "Priority")


def validate_status(value):
    return _match_choice(value, STATUSES, "Status")


def validate_date(value, label="Date", required=True):
    """Parse YYYY-MM-DD strictly (rejects 2026-02-30, '7/12/2026', etc.)."""
    text = str(value or "").strip()
    if not text:
        if required:
            raise ValidationError(f"{label} is required (format YYYY-MM-DD).")
        return ""
    try:
        parsed = datetime.strptime(text, DATE_FMT).date()
    except ValueError:
        raise ValidationError(f"{label} '{text}' is not a valid date (use YYYY-MM-DD).") from None
    return parsed.strftime(DATE_FMT)


def validate_minutes(value, label="Minutes", required=False):
    """Whole minutes between 0 and MINUTES_MAX inclusive."""
    text = str(value if value is not None else "").strip()
    if text == "":
        if required:
            raise ValidationError(f"{label} is required.")
        return ""
    try:
        number = float(text)
    except ValueError:
        raise ValidationError(f"{label} must be a number (got '{text}').") from None
    if number != int(number):
        raise ValidationError(f"{label} must be a whole number.")
    number = int(number)
    if number < 0 or number > MINUTES_MAX:
        raise ValidationError(f"{label} must be between 0 and {MINUTES_MAX}.")
    return number


def validate_task_id(value):
    try:
        number = int(str(value).strip())
    except ValueError:
        raise ValidationError(f"Task id must be a whole number (got '{value}').") from None
    if number < 1:
        raise ValidationError("Task id must be 1 or greater.")
    return number


def check_date_order(created, due=None, completed=None):
    """Cross-field rules: due >= created, completed >= created."""
    c = datetime.strptime(created, DATE_FMT).date()
    if due:
        if datetime.strptime(due, DATE_FMT).date() < c:
            raise ValidationError("Due date cannot be earlier than the created date.")
    if completed:
        if datetime.strptime(completed, DATE_FMT).date() < c:
            raise ValidationError("Completed date cannot be earlier than the created date.")


def today_str():
    return date.today().strftime(DATE_FMT)
