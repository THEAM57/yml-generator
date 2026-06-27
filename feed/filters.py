"""Product eligibility filter for the YML feed.

Business rules for inclusion are centralised here so that:
- they are readable and testable in isolation,
- changing a rule does not require touching the XML-building code.

Inclusion criteria (ALL must be satisfied):
    1. Product is active (``is_active=True``).
    2. The product's category exists and is active.
    3. Product name is non-empty.
    4. Price is greater than zero.
    5. ``image_url`` is present (non-empty).
    6. ``image_url`` starts with ``http://`` or ``https://``.
"""

from __future__ import annotations

from decimal import Decimal
from typing import Any

from feed.utils import parse_price

# Accepted URL schemes for product images
_VALID_IMAGE_SCHEMES = ("http://", "https://")


def build_active_category_index(categories: list[dict[str, Any]]) -> set[int]:
    """Return a set of IDs for all *active* categories.

    Args:
        categories: The full list of category dicts (each must have
            ``"id"`` and ``"is_active"`` keys).

    Returns:
        A ``set`` of integer category IDs that are active.
    """
    return {cat["id"] for cat in categories if cat.get("is_active")}


def is_product_eligible(
    product: dict[str, Any],
    active_category_ids: set[int],
) -> bool:
    """Return ``True`` if *product* satisfies all feed-inclusion rules.

    Each rule is checked in isolation with an early-return so the
    reason for rejection is deterministic and the function stays readable.

    Args:
        product: A single product dict from the data source.
        active_category_ids: Pre-computed set of active category IDs
            (use :func:`build_active_category_index` to build it).

    Returns:
        ``True`` when the product should be included in the feed.
    """
    # Rule 1: product must be active
    if not product.get("is_active"):
        return False

    # Rule 2: category must exist and be active
    if product.get("category_id") not in active_category_ids:
        return False

    # Rule 3: name must be non-empty
    if not product.get("name", "").strip():
        return False

    # Rule 4: price must be parseable and strictly greater than zero
    price = parse_price(product.get("price"))
    if price is None or price <= Decimal("0"):
        return False

    # Rules 5–6: image_url must be present and use a valid scheme
    image_url: str | None = product.get("image_url")
    if not image_url:
        return False
    if not image_url.startswith(_VALID_IMAGE_SCHEMES):
        return False

    return True
