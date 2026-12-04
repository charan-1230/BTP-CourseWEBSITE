"""Time helpers. Store UTC; compare deadlines with server time; display in the configured zone."""
from datetime import datetime, timezone
from zoneinfo import ZoneInfo

from app.core.config import get_settings


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


def to_display_tz(dt: datetime | None) -> datetime | None:
    if dt is None:
        return None
    return dt.astimezone(ZoneInfo(get_settings().timezone_display))
