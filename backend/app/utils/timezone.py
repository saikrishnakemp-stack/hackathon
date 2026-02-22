from datetime import datetime, date
from zoneinfo import ZoneInfo

IST_ZONE = ZoneInfo("Asia/Kolkata")


def ist_now() -> datetime:
    return datetime.now(IST_ZONE)


def ist_now_naive() -> datetime:
    return ist_now().replace(tzinfo=None)


def ist_today() -> date:
    return ist_now().date()
