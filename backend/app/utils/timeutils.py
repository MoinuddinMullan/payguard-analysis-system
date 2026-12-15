"""UTC storage & IST (Asia/Kolkata) display / date-boundary utilities."""

from __future__ import annotations

from datetime import UTC, date, datetime, time, timedelta
from zoneinfo import ZoneInfo

IST = ZoneInfo("Asia/Kolkata")


def utc_now() -> datetime:
    return datetime.now(UTC)


def ist_now() -> datetime:
    return datetime.now(IST)


def ensure_utc(dt: datetime) -> datetime:
    if dt.tzinfo is None:
        return dt.replace(tzinfo=UTC)
    return dt.astimezone(UTC)


def to_iso_z(dt: datetime | None) -> str | None:
    if dt is None:
        return None
    utc_dt = ensure_utc(dt)
    return utc_dt.isoformat().replace("+00:00", "Z")


def to_ist_display(dt: datetime | None) -> str | None:
    if dt is None:
        return None
    ist_dt = ensure_utc(dt).astimezone(IST)
    return ist_dt.strftime("%d %b %Y, %H:%M:%S IST")


def parse_ist_date_bounds(
    date_from: date | str | None,
    date_to: date | str | None,
    range_key: str | None = None,
    max_days: int = 366,
) -> tuple[datetime, datetime, datetime, datetime]:
    """Return (start_utc, end_utc, prev_start_utc, prev_end_utc) using IST day boundaries.

    Relative ranges end at *now* (IST). Custom dates interpret date_from at 00:00:00 IST
    and date_to at 23:59:59.999999 IST.
    """
    now_ist = ist_now()
    if range_key == "this_month":
        start_ist = datetime.combine(now_ist.date().replace(day=1), time.min, tzinfo=IST)
        end_ist = now_ist
    elif range_key == "last_month":
        first_this = now_ist.date().replace(day=1)
        end_date = first_this - timedelta(days=1)
        start_ist = datetime.combine(end_date.replace(day=1), time.min, tzinfo=IST)
        end_ist = datetime.combine(end_date, time.max, tzinfo=IST)
    elif range_key == "ytd":
        start_ist = datetime.combine(now_ist.date().replace(month=1, day=1), time.min, tzinfo=IST)
        end_ist = now_ist
    elif range_key == "all":
        start_ist = datetime.combine(date(1970, 1, 1), time.min, tzinfo=IST)
        end_ist = now_ist
    elif range_key == "month" and date_from:
        text = str(date_from)
        try:
            month_start = date.fromisoformat(text + "-01")
        except Exception as exc:
            raise ValueError("month must be YYYY-MM.") from exc
        if month_start.month == 12:
            next_month = month_start.replace(year=month_start.year + 1, month=1)
        else:
            next_month = month_start.replace(month=month_start.month + 1)
        start_ist = datetime.combine(month_start, time.min, tzinfo=IST)
        end_ist = datetime.combine(next_month - timedelta(days=1), time.max, tzinfo=IST)
    elif range_key in (None, "30d", "7d", "90d", "today") and not (date_from or date_to):
        end_ist = now_ist
        if range_key == "today":
            start_ist = datetime.combine(now_ist.date(), time.min, tzinfo=IST)
        elif range_key == "7d":
            start_ist = datetime.combine(now_ist.date() - timedelta(days=6), time.min, tzinfo=IST)
        elif range_key == "90d":
            start_ist = datetime.combine(now_ist.date() - timedelta(days=89), time.min, tzinfo=IST)
        else:  # 30d default
            start_ist = datetime.combine(now_ist.date() - timedelta(days=29), time.min, tzinfo=IST)
    else:
        if date_from is None or date_to is None:
            raise ValueError("Both date_from and date_to are required for custom range.")
        df = date.fromisoformat(date_from) if isinstance(date_from, str) else date_from
        dt_val = date.fromisoformat(date_to) if isinstance(date_to, str) else date_to
        if df > dt_val:
            raise ValueError("date_from must be less than or equal to date_to.")
        if (dt_val - df).days > max_days:
            raise ValueError(f"Date range cannot exceed {max_days} days.")
        start_ist = datetime.combine(df, time.min, tzinfo=IST)
        end_ist = datetime.combine(dt_val, time.max, tzinfo=IST)

    start_utc = start_ist.astimezone(UTC)
    end_utc = end_ist.astimezone(UTC)
    span = end_utc - start_utc
    prev_end_utc = start_utc - timedelta(microseconds=1)
    prev_start_utc = prev_end_utc - span
    return start_utc, end_utc, prev_start_utc, prev_end_utc
