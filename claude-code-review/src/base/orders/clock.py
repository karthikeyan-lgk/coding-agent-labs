"""Time helpers. Everything is stored in UTC."""
from datetime import date, datetime, timezone
from zoneinfo import ZoneInfo


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


def local_day(moment: datetime, tz: str) -> date:
    """The calendar day in time zone `tz` at that moment."""
    return moment.astimezone(ZoneInfo(tz)).date()
