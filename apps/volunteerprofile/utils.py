from __future__ import annotations


def convert_decimal_hours_to_display(decimal_hours):
    """
    Convert decimal hours to display format (hours.minutes).
    Backend stores: 7.25 (7 hours and 15 minutes in decimal)
    Display format: 7.15 (7 hours and 15 minutes)

    Args:
        decimal_hours: The decimal representation of hours (e.g., 7.25)

    Returns:
        str: The display format (e.g., "7.15")
    """
    if decimal_hours is None:
        return "0.00"

    # Extract the whole hours
    hours = int(decimal_hours)

    # Extract the decimal part and convert to minutes
    decimal_part = decimal_hours - hours
    minutes = round(decimal_part * 60)

    # Format minutes to always be 2 digits
    formatted_minutes = str(minutes).zfill(2)

    # Return in the format "hours.minutes"
    return f"{hours}.{formatted_minutes}"
