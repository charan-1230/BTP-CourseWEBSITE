"""Time helpers. Store UTC; compare deadlines with server time; display in the configured zone."""
from datetime import datetime, timezone
from zoneinfo import ZoneInfo

from app.core.config import get_settings
from app.core.exceptions import ValidationFailed


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


def to_display_tz(dt: datetime | None) -> datetime | None:
    if dt is None:
        return None
    return dt.astimezone(ZoneInfo(get_settings().timezone_display))


def parse_local_datetime(value: str | None) -> datetime | None:
    """Form value like 2027-03-01T17:30, entered in the display zone -> aware UTC datetime. Blank -> None."""
    if value is None or not value.strip():
        return None
    try:
        local = datetime.fromisoformat(value.strip()).replace(tzinfo=ZoneInfo(get_settings().timezone_display))
    except ValueError:
        raise ValidationFailed("Enter the deadline as a date and time.") from None
    return local.astimezone(timezone.utc)
