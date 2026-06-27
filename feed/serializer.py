"""XML DOM builders for individual YML feed sections.

All XML construction goes through ``xml.etree.ElementTree`` so that
special characters (&, <, >, ") are escaped automatically — string
concatenation is intentionally avoided here.

Public API:
    build_categories_element  – produces the <categories> subtree
    build_offer_element       – produces a single <offer> subtree
"""

from __future__ import annotations

import xml.etree.ElementTree as ET
from decimal import Decimal
from typing import Any

from feed.utils import format_price, parse_price

_BASE_URL = "https://example.test"
_CURRENCY_ID = "RUB"


def build_categories_element(
    categories: list[dict[str, Any]],
    included_category_ids: set[int],
) -> ET.Element:
    """Build the ``<categories>`` XML element.

    Only categories whose IDs appear in *included_category_ids* are
    emitted, and each ID appears exactly once, sorted ascending.

    Args:
        categories: Full list of category dicts with ``"id"`` and ``"name"``.
        included_category_ids: Set of category IDs actually used by the
            filtered product list.

    Returns:
        An ``ET.Element`` named ``categories`` ready to be appended to
        the shop element.
    """
    categories_el = ET.Element("categories")

    # Sort by id to guarantee deterministic order
    relevant = sorted(
        (cat for cat in categories if cat["id"] in included_category_ids),
        key=lambda c: c["id"],
    )

    for cat in relevant:
        cat_el = ET.SubElement(categories_el, "category", id=str(cat["id"]))
        cat_el.text = cat["name"]

    return categories_el


def build_offer_element(product: dict[str, Any]) -> ET.Element:
    """Build a single ``<offer>`` XML element for *product*.

    Assumes the product has already been validated by the eligibility
    filter — i.e. ``price > 0``, ``image_url`` is present and valid.

    The function uses ``ET.SubElement`` for every child so that all
    text content is XML-escaped automatically.

    Args:
        product: A validated product dict.

    Returns:
        An ``ET.Element`` named ``offer``.
    """
    price: Decimal = parse_price(product["price"])  # type: ignore[assignment]
    old_price: Decimal | None = _resolve_old_price(price, product.get("old_price"))
    available: str = "true" if product["stock"] > 0 else "false"

    offer_el = ET.Element(
        "offer",
        id=str(product["id"]),
        available=available,
    )

    # <url>
    url_el = ET.SubElement(offer_el, "url")
    url_el.text = f"{_BASE_URL}/products/{product['slug']}/"

    # <price>
    price_el = ET.SubElement(offer_el, "price")
    price_el.text = format_price(price)

    # <oldprice> — only when old_price is valid and strictly greater than price
    if old_price is not None:
        old_price_el = ET.SubElement(offer_el, "oldprice")
        old_price_el.text = format_price(old_price)

    # <currencyId>
    currency_el = ET.SubElement(offer_el, "currencyId")
    currency_el.text = _CURRENCY_ID

    # <categoryId>
    category_el = ET.SubElement(offer_el, "categoryId")
    category_el.text = str(product["category_id"])

    # <picture>
    picture_el = ET.SubElement(offer_el, "picture")
    picture_el.text = product["image_url"]

    # <name>
    name_el = ET.SubElement(offer_el, "name")
    name_el.text = product["name"]

    # <description> — omit when empty
    description = product.get("description", "")
    if description:
        desc_el = ET.SubElement(offer_el, "description")
        desc_el.text = description

    return offer_el


# ---------------------------------------------------------------------------
# Internal helpers
# ---------------------------------------------------------------------------

def _resolve_old_price(
    current_price: Decimal,
    raw_old_price: str | None,
) -> Decimal | None:
    """Return a valid old price or ``None``.

    An old price is valid when:
        - It is parseable as a positive decimal.
        - It is strictly greater than the current price.

    Args:
        current_price: The already-parsed current product price.
        raw_old_price: The raw string value from the product dict.

    Returns:
        A ``Decimal`` old price, or ``None`` if the rules are not met.
    """
    old_price = parse_price(raw_old_price)
    if old_price is None or old_price <= Decimal("0"):
        return None
    if old_price <= current_price:
        return None
    return old_price
