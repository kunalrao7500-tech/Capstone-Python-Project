"""Custom exception hierarchy so callers can handle each failure kind separately."""


class TrackerError(Exception):
    """Base class for all application errors."""


class ValidationError(TrackerError):
    """A user-supplied value is missing, malformed or out of range."""


class TaskNotFoundError(TrackerError):
    """No task exists with the requested id."""


class StorageError(TrackerError):
    """The data file could not be read, parsed or written."""
