"""YML feed generator for Yandex Direct.

Usage (standalone):
    python feed_task.py

The entry point calls ``build_yml()`` with the bundled sample data and
prints the resulting XML to stdout.

Constraints (from the task specification):
    - ``CATEGORIES`` and ``PRODUCTS`` are not modified.
    - The signature ``build_yml(products, categories, generated_at)``
      is preserved unchanged.
    - XML is built via the DOM API — no raw string concatenation.
"""

from __future__ import annotations

import xml.etree.ElementTree as ET
from datetime import datetime
from typing import Any

from feed.filters import build_active_category_index, is_product_eligible
from feed.serializer import build_categories_element, build_offer_element
from feed.utils import format_generated_at

# ---------------------------------------------------------------------------
# Source data — must not be modified
# ---------------------------------------------------------------------------

CATEGORIES = [
    {
        "id": 1,
        "name": "Чай",
        "is_active": True,
    },
    {
        "id": 2,
        "name": "Посуда",
        "is_active": True,
    },
    {
        "id": 3,
        "name": "Подарочные наборы",
        "is_active": False,
    },
]

PRODUCTS = [
    {
        "id": 101,
        "name": 'Чай "Лес & травы" <сбор №1>',
        "slug": "les-i-travy",
        "category_id": 1,
        "price": "490.00",
        "old_price": "590.00",
        "stock": 12,
        "description": "Вкус: мята & чабрец > классический чай",
        "image_url": "https://example.test/media/tea-101.jpg",
        "is_active": True,
    },
    {
        "id": 102,
        "name": "Чайник стеклянный",
        "slug": "glass-teapot",
        "category_id": 2,
        "price": "1500.00",
        "old_price": "1400.00",   # less than price → must NOT be emitted
        "stock": 0,
        "description": "Стеклянный чайник объёмом 800 мл",
        "image_url": "https://example.test/media/teapot-102.jpg",
        "is_active": True,
    },
    {
        "id": 103,
        "name": "Скрытый товар",
        "slug": "hidden-product",
        "category_id": 1,
        "price": "350.00",
        "old_price": None,
        "stock": 5,
        "description": "Товар отключён администратором",
        "image_url": "https://example.test/media/product-103.jpg",
        "is_active": False,          # excluded: inactive product
    },
    {
        "id": 104,
        "name": "Пробник чая",
        "slug": "tea-sample",
        "category_id": 1,
        "price": "0.00",             # excluded: price == 0
        "old_price": None,
        "stock": 30,
        "description": "Бесплатный пробник",
        "image_url": "https://example.test/media/product-104.jpg",
        "is_active": True,
    },
    {
        "id": 105,
        "name": "Чашка фарфоровая",
        "slug": "porcelain-cup",
        "category_id": 2,
        "price": "700.00",
        "old_price": "900.00",
        "stock": 4,
        "description": "Фарфоровая чашка",
        "image_url": None,           # excluded: no image
        "is_active": True,
    },
    {
        "id": 106,
        "name": "Подарочный набор",
        "slug": "gift-set",
        "category_id": 3,            # excluded: category 3 is inactive
        "price": "2500.00",
        "old_price": "3000.00",
        "stock": 2,
        "description": "Товар находится в неактивной категории",
        "image_url": "https://example.test/media/product-106.jpg",
        "is_active": True,
    },
    {
        "id": 107,
        "name": "Чай улун молочный",
        "slug": "milk-oolong",
        "category_id": 1,
        "price": "700.50",
        "old_price": None,
        "stock": 3,
        "description": "",           # empty → <description> must be omitted
        "image_url": "https://example.test/media/product-107.jpg",
        "is_active": True,
    },
]

# ---------------------------------------------------------------------------
# Feed builder — public API
# ---------------------------------------------------------------------------

_XML_DECLARATION = '<?xml version="1.0" encoding="UTF-8"?>'

_SHOP_NAME = "Test Shop"
_SHOP_COMPANY = "Test Company"
_SHOP_URL = "https://example.test"
_CURRENCY_ID = "RUB"
_CURRENCY_RATE = "1"


def build_yml(
    products: list[dict[str, Any]],
    categories: list[dict[str, Any]],
    generated_at: datetime,
) -> str:
    """Build a valid YML catalog XML document for Yandex Direct.

    The function:
    1. Filters products according to all eligibility rules.
    2. Collects the unique set of categories referenced by eligible products.
    3. Constructs a well-formed XML document using the DOM API (so that
       all text content is properly escaped).
    4. Returns the document as a UTF-8-compatible Unicode string.

    Args:
        products:     Full list of product dicts (not modified).
        categories:   Full list of category dicts (not modified).
        generated_at: The moment the feed is generated; formatted as
                      ``YYYY-MM-DD HH:MM`` in the root element attribute.

    Returns:
        A Unicode string containing a complete, valid YML XML document.
    """
    active_category_ids = build_active_category_index(categories)

    # ------------------------------------------------------------------
    # Filter and sort eligible products
    # ------------------------------------------------------------------
    eligible_products: list[dict[str, Any]] = sorted(
        (p for p in products if is_product_eligible(p, active_category_ids)),
        key=lambda p: p["id"],
    )

    # ------------------------------------------------------------------
    # Collect category IDs actually used in this feed (preserves order)
    # ------------------------------------------------------------------
    category_ids_in_feed: set[int] = {p["category_id"] for p in eligible_products}

    # ------------------------------------------------------------------
    # Build the XML tree
    # ------------------------------------------------------------------
    root = ET.Element(
        "yml_catalog",
        date=format_generated_at(generated_at),
    )
    shop = ET.SubElement(root, "shop")

    # Shop metadata
    _add_text_element(shop, "name", _SHOP_NAME)
    _add_text_element(shop, "company", _SHOP_COMPANY)
    _add_text_element(shop, "url", _SHOP_URL)

    # Currencies
    currencies = ET.SubElement(shop, "currencies")
    ET.SubElement(currencies, "currency", id=_CURRENCY_ID, rate=_CURRENCY_RATE)

    # Categories — unique, sorted, only those present in the feed
    shop.append(build_categories_element(categories, category_ids_in_feed))

    # Offers
    offers = ET.SubElement(shop, "offers")
    for product in eligible_products:
        offers.append(build_offer_element(product))

    # ------------------------------------------------------------------
    # Serialise — ET.tostring produces a unicode string without BOM
    # ------------------------------------------------------------------
    body = ET.tostring(root, encoding="unicode")
    return f"{_XML_DECLARATION}{body}"


# ---------------------------------------------------------------------------
# Internal helpers
# ---------------------------------------------------------------------------

def _add_text_element(parent: ET.Element, tag: str, text: str) -> ET.Element:
    """Append a simple ``<tag>text</tag>`` child to *parent* and return it."""
    el = ET.SubElement(parent, tag)
    el.text = text
    return el


# ---------------------------------------------------------------------------
# Entrypoint
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    result = build_yml(
        products=PRODUCTS,
        categories=CATEGORIES,
        generated_at=datetime(2026, 6, 18, 12, 0),
    )
    print(result)
