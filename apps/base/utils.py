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

    DEPRECATED: Use calculate_fixed_cycle_dates() for fixed calendar cycles instead.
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


def get_current_cycle_index(cycle_type: str, reference_date: date) -> int:
    """
    Determine the current cycle index based on the reference date.

    Args:
        cycle_type: One of 'monthly', 'quarterly', 'semi_annual', 'annual'
        reference_date: Date to use for determining current cycle

    Returns:
        Current cycle index (1-12 for monthly, 1-4 for quarterly, 1-2 for semi-annual, 1 for annual)
    """
    month = reference_date.month

    if cycle_type == "monthly":
        return month  # 1-12
    elif cycle_type == "quarterly":
        # Q1: Jan-Mar (1-3), Q2: Apr-Jun (4-6), Q3: Jul-Sep (7-9), Q4: Oct-Dec (10-12)
        return ((month - 1) // 3) + 1  # Returns 1-4
    elif cycle_type == "semi_annual":
        # Cycle 1: Jan-Jun (1-6), Cycle 2: Jul-Dec (7-12)
        return 1 if month <= 6 else 2
    elif cycle_type == "annual":
        return 1  # Always 1 for annual
    else:
        return 1  # Default fallback


def calculate_fixed_cycle_dates(
    cycle_type: str = "monthly",
    cycle_scope: str = "current",
    cycle_year: int | None = None,
    cycle_index: int | None = None,
    reference_date: date | None = None,
) -> tuple[date, date]:
    """
    Calculate deterministic start_date and end_date for a fixed calendar cycle.

    This function strictly follows fixed calendar boundaries and never uses rolling windows.

    Args:
        cycle_type: One of 'monthly', 'quarterly', 'semi_annual', 'annual' (default: 'monthly')
        cycle_scope: One of 'current', 'previous', 'custom' (default: 'current')
        cycle_year: Year for the cycle (only required for 'custom' scope, defaults to current year)
        cycle_index: Cycle index (monthly: 1-12, quarterly: 1-4, semi-annual: 1-2, annual: 1)
                     Defaults to current cycle index based on reference_date
        reference_date: Date to use for determining "current" (defaults to today)

    Returns:
        Tuple of (start_date, end_date) representing the fixed calendar cycle boundaries

    Examples:
        # Current monthly cycle (if today is 2025-12-30)
        >>> calculate_fixed_cycle_dates('monthly', 'current')
        (date(2025, 12, 1), date(2025, 12, 31))

        # Previous quarterly cycle (if today is 2025-12-30, we're in Q4, so previous is Q3)
        >>> calculate_fixed_cycle_dates('quarterly', 'previous')
        (date(2025, 7, 1), date(2025, 9, 30))

        # Custom cycle: Q2 of 2024
        >>> calculate_fixed_cycle_dates('quarterly', 'custom', cycle_year=2024, cycle_index=2)
        (date(2024, 4, 1), date(2024, 6, 30))
    """
    from calendar import monthrange

    # Apply defaults
    if reference_date is None:
        reference_date = timezone.now().date()

    # Determine the target year and index based on scope
    if cycle_scope == "custom":
        # Custom scope: use provided year and index (with defaults)
        target_year = cycle_year if cycle_year is not None else reference_date.year
        target_index = (
            cycle_index
            if cycle_index is not None
            else get_current_cycle_index(cycle_type, reference_date)
        )

    elif cycle_scope == "previous":
        # Previous scope: calculate the immediately preceding cycle
        current_index = get_current_cycle_index(cycle_type, reference_date)
        current_year = reference_date.year

        if current_index == 1:
            # If we're in the first cycle, previous is the last cycle of previous year
            target_year = current_year - 1
            if cycle_type == "monthly":
                target_index = 12
            elif cycle_type == "quarterly":
                target_index = 4
            elif cycle_type == "semi_annual":
                target_index = 2
            else:  # annual
                target_index = 1
        else:
            # Otherwise, just go back one cycle in the same year
            target_year = current_year
            target_index = current_index - 1

    else:  # cycle_scope == "current" or any other value defaults to current
        # Current scope: use current year and current cycle index
        target_year = reference_date.year
        target_index = get_current_cycle_index(cycle_type, reference_date)

    # Calculate start_date and end_date based on cycle_type and target_index
    if cycle_type == "monthly":
        # Monthly: 1st to last day of the month
        # target_index is 1-12
        start_date = date(target_year, target_index, 1)
        last_day = monthrange(target_year, target_index)[1]
        end_date = date(target_year, target_index, last_day)

    elif cycle_type == "quarterly":
        # Quarterly: Q1 (1-3), Q2 (4-6), Q3 (7-9), Q4 (10-12)
        # target_index is 1-4
        start_month = ((target_index - 1) * 3) + 1
        end_month = start_month + 2

        start_date = date(target_year, start_month, 1)
        last_day = monthrange(target_year, end_month)[1]
        end_date = date(target_year, end_month, last_day)

    elif cycle_type == "semi_annual":
        # Semi-Annual: Cycle 1 (Jan-Jun), Cycle 2 (Jul-Dec)
        # target_index is 1-2
        if target_index == 1:
            start_date = date(target_year, 1, 1)
            end_date = date(target_year, 6, 30)
        else:  # target_index == 2
            start_date = date(target_year, 7, 1)
            end_date = date(target_year, 12, 31)

    else:  # cycle_type == "annual"
        # Annual: Jan 1 - Dec 31
        start_date = date(target_year, 1, 1)
        end_date = date(target_year, 12, 31)

    return start_date, end_date


def build_stats_q_from_date_range(start_date: date, end_date: date) -> Q:
    """
    Build a Django Q() filter for statistics models based on a date range.

    This function converts a date range into a Q filter that matches all (year, month) pairs
    within that range.

    Args:
        start_date: Start of the date range (inclusive)
        end_date: End of the date range (inclusive)

    Returns:
        Q object filtering (year=Y, month=M) pairs for all months in the date range
    """
    q = Q()

    current = start_date.replace(day=1)  # Start from the 1st of the start month
    end = end_date.replace(day=1)  # End at the 1st of the end month

    while current <= end:
        q |= Q(year=current.year, month=current.month)
        # Move to next month
        if current.month == 12:
            current = current.replace(year=current.year + 1, month=1)
        else:
            current = current.replace(month=current.month + 1)

    return q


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
