from datetime import UTC, datetime


def now() -> datetime:
    """The one clock the app reads, so tests can set the time."""
    return datetime.now(UTC)
