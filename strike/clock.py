from datetime import datetime, time
from zoneinfo import ZoneInfo

ET = ZoneInfo("America/New_York")
OPEN = time(9, 30)
CLOSE = time(16, 0)


def et(now: datetime) -> datetime:
    return now.astimezone(ET)


def in_session(now: datetime) -> bool:
    t = et(now).time()
    return OPEN <= t < CLOSE
