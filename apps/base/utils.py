from __future__ import annotations

from datetime import date
from datetime import datetime

from dateutil.relativedelta import relativedelta
from django.db.models import Q
from django.utils import timezone


def year_month_from_date(dt: date) -> tuple[int, int]:
    """Return (year, month) tuple from a date or datetime-like object."""
    return dt.year, dt.month


def compute_month_year_pairs(
    duration: int, end_date: date | None = None
) -> list[tuple[int, int]]:
    """
    Compute inclusive list of (year, month) pairs for the last `duration` months ending at end_date (or today).
    Example: duration=3, end_date=2025-12-23 -> [(2025,10),(2025,11),(2025,12)]
    """
    if end_date is None:
        end_date = timezone.now().date()
    pairs: list[tuple[int, int]] = []
    # start at the first month in the window
    start = end_date - relativedelta(months=duration - 1)
    cur = start.replace(day=1)
    for i in range(duration):
        pairs.append((cur.year, cur.month))
        cur = cur + relativedelta(months=1)
    return pairs


def compute_years(duration: int, end_date: date | None = None) -> list[int]:
    if end_date is None:
        end_date = timezone.now().date()
    end_year = end_date.year
    start_year = end_year - (duration - 1)
    return list(range(start_year, end_year + 1))


def build_stats_q_for_period(unit: str, duration: int, end_date: date | None = None) -> Q:
    """
    Build a Django Q() filter for statistics models (which have `year` and `month` nullable).

    - For unit=='month': returns OR of (year=Y, month=M) pairs for the last `duration` months.
    - For unit=='year': returns Q(year__in=[...]) matching the last `duration` years.

    Note: this function does NOT attempt to handle precedence between month-rows and year-rows; caller
    should decide how to de-duplicate or prefer month-level rows when necessary.
    """
    if unit == "month":
        pairs = compute_month_year_pairs(duration, end_date=end_date)
        q = Q()
        for y, m in pairs:
            q |= Q(year=y, month=m)
        return q

    # default to year
    years = compute_years(duration, end_date=end_date)
    return Q(year__in=years)


def format_datetime_for_locale(
    dt: datetime, locale: str = "en", format_type: str = "full"
) -> str:
    """
    Format datetime with proper locale-specific AM/PM translation.

    Args:
        dt: datetime object to format
        locale: 'en' or 'ar' for English or Arabic
        format_type: 'full' for full date and time, 'time_only' for time only

    Returns:
        Formatted datetime string with proper AM/PM translation
        Arabic uses: ص (AM) and م (PM)
        English uses: AM and PM
    """
    if locale == "ar":
        # Arabic format using ص (AM) and م (PM)
        if format_type == "time_only":
            # Format: HH:MM ص/م
            hour = dt.hour
            minute = dt.minute
            if hour == 0:
                hour_12 = 12
                period = "ص"
            elif hour < 12:
                hour_12 = hour
                period = "ص"
            elif hour == 12:
                hour_12 = 12
                period = "م"
            else:
                hour_12 = hour - 12
                period = "م"
            return f"{hour_12:02d}:{minute:02d} {period}"
        else:
            # Format: DD/MM/YYYY الساعة HH:MM ص/م
            date_part = dt.strftime("%d/%m/%Y")
            hour = dt.hour
            minute = dt.minute
            if hour == 0:
                hour_12 = 12
                period = "ص"
            elif hour < 12:
                hour_12 = hour
                period = "ص"
            elif hour == 12:
                hour_12 = 12
                period = "م"
            else:
                hour_12 = hour - 12
                period = "م"
            return f"{date_part} الساعة {hour_12:02d}:{minute:02d} {period}"
    else:
        # English format
        if format_type == "time_only":
            # Format: HH:MM AM/PM
            return dt.strftime("%I:%M %p")
        else:
            # Format: Month DD, YYYY at HH:MM AM/PM
            return dt.strftime("%B %d, %Y at %I:%M %p")
