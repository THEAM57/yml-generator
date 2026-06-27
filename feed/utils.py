"""Utility helpers for YML feed generation.

Handles price formatting and date formatting — kept intentionally
thin so they are easy to unit-test in isolation.
"""

from __future__ import annotations

from datetime import datetime
from decimal import Decimal, InvalidOperation


DATE_FORMAT = "%Y-%m-%d %H:%M"


def format_generated_at(generated_at: datetime) -> str:
    """Return *generated_at* as the string required by the YML spec.

    The Yandex YML catalog date attribute expects ``YYYY-MM-DD HH:MM``.

    Args:
        generated_at: A ``datetime`` object representing the generation moment.

    Returns:
        A formatted string, e.g. ``"2026-06-18 12:00"``.
    """
    return generated_at.strftime(DATE_FORMAT)


def parse_price(raw: str | None) -> Decimal | None:
    """Parse a raw price string into a ``Decimal``.

    Returns ``None`` if the value is ``None``, empty, or not a valid number.

    Args:
        raw: A string such as ``"490.00"`` or ``None``.

    Returns:
        A ``Decimal`` instance, or ``None`` on parse failure.
    """
    if not raw:
        return None
    try:
        return Decimal(str(raw))
    except InvalidOperation:
        return None


def format_price(value: Decimal) -> str:
    """Format a ``Decimal`` price as required by the YML spec.

    The spec requires a dot as the decimal separator and exactly two
    decimal places, e.g. ``"490.00"``.

    Args:
        value: A valid, positive ``Decimal`` price.

    Returns:
        A string with exactly two decimal places, dot-separated.
    """
    return f"{value:.2f}"
