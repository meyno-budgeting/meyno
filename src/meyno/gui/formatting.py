"""
Formatting helpers for the GUI.

Pure functions with no Qt imports, so they can be unit tested directly.
Amounts are always integer cents, matching the rest of the codebase.
"""

import datetime as dt


def format_amount(cents: int) -> str:
    """
    Format integer cents as a bare number with thousands separators.

    Example: -15000 -> '-150.00', 200000 -> '2,000.00'.
    """
    magnitude = abs(cents)
    dollars, remainder = divmod(magnitude, 100)
    body = f"{dollars:,}.{remainder:02d}"
    return f"-{body}" if cents < 0 else body


def format_money(cents: int) -> str:
    """
    Format integer cents with a dollar sign.

    Example: 123456 -> '$1,234.56', -539478 -> '-$5,394.78'.
    """
    sign = "-" if cents < 0 else ""
    return f"{sign}${format_amount(abs(cents))}"


def format_date(day: dt.date) -> str:
    """
    Format a date the way the register displays it.

    Example: 2026-12-23 -> '12/23/26'.
    """
    return day.strftime("%m/%d/%y")
