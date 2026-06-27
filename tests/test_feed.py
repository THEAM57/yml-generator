"""Tests for the YML feed generator.

Run with:
    python -m pytest tests/ -v
"""

from __future__ import annotations

import re
import xml.etree.ElementTree as ET
from datetime import datetime
from decimal import Decimal

import pytest

from feed.filters import build_active_category_index, is_product_eligible
from feed.serializer import _resolve_old_price
from feed.utils import format_generated_at, format_price, parse_price
from feed_task import CATEGORIES, PRODUCTS, build_yml


GENERATED_AT = datetime(2026, 6, 18, 12, 0)


@pytest.fixture(scope="module")
def feed_xml() -> str:
    return build_yml(PRODUCTS, CATEGORIES, GENERATED_AT)


@pytest.fixture(scope="module")
def feed_root(feed_xml: str) -> ET.Element:
    return ET.fromstring(feed_xml)


@pytest.fixture(scope="module")
def active_cat_ids() -> set[int]:
    return build_active_category_index(CATEGORIES)


def _offer_ids(root: ET.Element) -> list[int]:
    return [int(o.attrib["id"]) for o in root.findall(".//offer")]


def _find_offer(root: ET.Element, offer_id: int) -> ET.Element | None:
    return root.find(f'.//offer[@id="{offer_id}"]')


class TestXmlValidity:
    """Spec §1 — результат должен парситься стандартным парсером."""

    def test_fromstring_does_not_raise(self, feed_xml: str) -> None:
        ET.fromstring(feed_xml)

    def test_xml_declaration_present(self, feed_xml: str) -> None:
        assert feed_xml.startswith('<?xml version="1.0" encoding="UTF-8"?>')

    def test_root_element_is_yml_catalog(self, feed_root: ET.Element) -> None:
        assert feed_root.tag == "yml_catalog"

    def test_shop_element_present(self, feed_root: ET.Element) -> None:
        assert feed_root.find("shop") is not None


class TestDateFormatting:
    """Spec §2 — дата в формате YYYY-MM-DD HH:MM."""

    def test_date_attribute_format(self, feed_root: ET.Element) -> None:
        assert feed_root.attrib["date"] == "2026-06-18 12:00"

    def test_format_generated_at_utility(self) -> None:
        dt = datetime(2024, 1, 5, 9, 7)
        assert format_generated_at(dt) == "2024-01-05 09:07"

    def test_format_generated_at_midnight(self) -> None:
        dt = datetime(2025, 12, 31, 0, 0)
        assert format_generated_at(dt) == "2025-12-31 00:00"


class TestProductFiltering:
    """Spec §3 — в фид попадают только подходящие товары."""

    def test_eligible_products_are_101_102_107(self, feed_root: ET.Element) -> None:
        assert _offer_ids(feed_root) == [101, 102, 107]

    def test_product_103_excluded_inactive_product(
        self, active_cat_ids: set[int]
    ) -> None:
        product = next(p for p in PRODUCTS if p["id"] == 103)
        assert not is_product_eligible(product, active_cat_ids)

    def test_product_104_excluded_zero_price(
        self, active_cat_ids: set[int]
    ) -> None:
        product = next(p for p in PRODUCTS if p["id"] == 104)
        assert not is_product_eligible(product, active_cat_ids)

    def test_product_105_excluded_no_image(
        self, active_cat_ids: set[int]
    ) -> None:
        product = next(p for p in PRODUCTS if p["id"] == 105)
        assert not is_product_eligible(product, active_cat_ids)

    def test_product_106_excluded_inactive_category(
        self, active_cat_ids: set[int]
    ) -> None:
        product = next(p for p in PRODUCTS if p["id"] == 106)
        assert not is_product_eligible(product, active_cat_ids)

    def test_eligible_requires_active_product(self) -> None:
        product = {"id": 1, "is_active": False, "category_id": 1,
                   "name": "X", "price": "100", "image_url": "https://x.test/img.jpg", "stock": 1}
        assert not is_product_eligible(product, {1})

    def test_eligible_requires_positive_price(self) -> None:
        product = {"id": 1, "is_active": True, "category_id": 1,
                   "name": "X", "price": "0.00", "image_url": "https://x.test/img.jpg", "stock": 1}
        assert not is_product_eligible(product, {1})

    def test_eligible_requires_non_empty_name(self) -> None:
        product = {"id": 1, "is_active": True, "category_id": 1,
                   "name": "   ", "price": "100", "image_url": "https://x.test/img.jpg", "stock": 1}
        assert not is_product_eligible(product, {1})

    def test_eligible_requires_valid_image_scheme(self) -> None:
        product = {"id": 1, "is_active": True, "category_id": 1,
                   "name": "X", "price": "100", "image_url": "ftp://x.test/img.jpg", "stock": 1}
        assert not is_product_eligible(product, {1})

    def test_eligible_requires_image_not_none(self) -> None:
        product = {"id": 1, "is_active": True, "category_id": 1,
                   "name": "X", "price": "100", "image_url": None, "stock": 1}
        assert not is_product_eligible(product, {1})

    def test_eligible_http_scheme_accepted(self) -> None:
        product = {"id": 1, "is_active": True, "category_id": 1,
                   "name": "X", "price": "100", "image_url": "http://x.test/img.jpg", "stock": 1}
        assert is_product_eligible(product, {1})


class TestCategories:
    """Spec §4 — только категории товаров из фида, без дублей."""

    def test_only_categories_1_and_2_present(self, feed_root: ET.Element) -> None:
        cat_ids = {int(c.attrib["id"]) for c in feed_root.findall(".//category")}
        assert cat_ids == {1, 2}

    def test_no_duplicate_categories(self, feed_root: ET.Element) -> None:
        cat_ids = [c.attrib["id"] for c in feed_root.findall(".//category")]
        assert len(cat_ids) == len(set(cat_ids))

    def test_category_order_ascending_by_id(self, feed_root: ET.Element) -> None:
        cat_ids = [int(c.attrib["id"]) for c in feed_root.findall(".//category")]
        assert cat_ids == sorted(cat_ids)

    def test_inactive_category_3_absent(self, feed_root: ET.Element) -> None:
        cat_ids = {int(c.attrib["id"]) for c in feed_root.findall(".//category")}
        assert 3 not in cat_ids

    def test_category_names_correct(self, feed_root: ET.Element) -> None:
        cats = {int(c.attrib["id"]): c.text for c in feed_root.findall(".//category")}
        assert cats[1] == "Чай"
        assert cats[2] == "Посуда"


class TestOfferOrdering:
    """Spec §5 — товары отсортированы по id."""

    def test_offer_ids_sorted(self, feed_root: ET.Element) -> None:
        ids = _offer_ids(feed_root)
        assert ids == sorted(ids)

    def test_exact_order_101_102_107(self, feed_root: ET.Element) -> None:
        assert _offer_ids(feed_root) == [101, 102, 107]


class TestAvailableAttribute:
    """Spec §6 — available = "true" если stock > 0, иначе "false"."""

    def test_offer_101_available_true(self, feed_root: ET.Element) -> None:
        offer = _find_offer(feed_root, 101)
        assert offer is not None
        assert offer.attrib["available"] == "true"

    def test_offer_102_available_false(self, feed_root: ET.Element) -> None:
        offer = _find_offer(feed_root, 102)
        assert offer is not None
        assert offer.attrib["available"] == "false"

    def test_offer_107_available_true(self, feed_root: ET.Element) -> None:
        offer = _find_offer(feed_root, 107)
        assert offer is not None
        assert offer.attrib["available"] == "true"

    def test_available_values_are_only_true_or_false(
        self, feed_root: ET.Element
    ) -> None:
        for offer in feed_root.findall(".//offer"):
            assert offer.attrib["available"] in ("true", "false")


class TestPriceFormatting:
    """Spec §7 — цена с точкой, два знака после запятой."""

    def test_offer_101_price(self, feed_root: ET.Element) -> None:
        offer = _find_offer(feed_root, 101)
        assert offer is not None
        assert offer.findtext("price") == "490.00"

    def test_offer_102_price(self, feed_root: ET.Element) -> None:
        offer = _find_offer(feed_root, 102)
        assert offer is not None
        assert offer.findtext("price") == "1500.00"

    def test_offer_107_price(self, feed_root: ET.Element) -> None:
        offer = _find_offer(feed_root, 107)
        assert offer is not None
        assert offer.findtext("price") == "700.50"

    def test_format_price_utility_two_decimals(self) -> None:
        assert format_price(Decimal("490")) == "490.00"

    def test_format_price_utility_preserves_decimals(self) -> None:
        assert format_price(Decimal("700.50")) == "700.50"

    def test_price_contains_dot_not_comma(self, feed_root: ET.Element) -> None:
        for offer in feed_root.findall(".//offer"):
            price_text = offer.findtext("price") or ""
            assert "," not in price_text
            assert "." in price_text


class TestOldPrice:
    """Spec §8 — <oldprice> только если указана и строго больше текущей цены."""

    def test_offer_101_oldprice_present(self, feed_root: ET.Element) -> None:
        offer = _find_offer(feed_root, 101)
        assert offer is not None
        assert offer.findtext("oldprice") == "590.00"

    def test_offer_102_oldprice_absent(self, feed_root: ET.Element) -> None:
        # old_price=1400 < price=1500, поэтому элемент не выводится
        offer = _find_offer(feed_root, 102)
        assert offer is not None
        assert offer.find("oldprice") is None

    def test_offer_107_oldprice_absent(self, feed_root: ET.Element) -> None:
        # old_price=None
        offer = _find_offer(feed_root, 107)
        assert offer is not None
        assert offer.find("oldprice") is None

    def test_resolve_old_price_none_when_equal(self) -> None:
        assert _resolve_old_price(Decimal("100"), "100.00") is None

    def test_resolve_old_price_none_when_lower(self) -> None:
        assert _resolve_old_price(Decimal("1500"), "1400.00") is None

    def test_resolve_old_price_none_when_null(self) -> None:
        assert _resolve_old_price(Decimal("100"), None) is None

    def test_resolve_old_price_valid(self) -> None:
        result = _resolve_old_price(Decimal("490"), "590.00")
        assert result == Decimal("590.00")

    def test_resolve_old_price_none_when_zero(self) -> None:
        assert _resolve_old_price(Decimal("100"), "0.00") is None


class TestOfferStructure:
    """Spec §9 — структура каждого предложения."""

    REQUIRED_TAGS = {"url", "price", "currencyId", "categoryId", "picture", "name"}

    def test_offer_101_has_all_required_fields(self, feed_root: ET.Element) -> None:
        offer = _find_offer(feed_root, 101)
        assert offer is not None
        present = {child.tag for child in offer}
        assert self.REQUIRED_TAGS.issubset(present)

    def test_offer_101_url(self, feed_root: ET.Element) -> None:
        offer = _find_offer(feed_root, 101)
        assert offer is not None
        assert offer.findtext("url") == "https://example.test/products/les-i-travy/"

    def test_offer_101_currency(self, feed_root: ET.Element) -> None:
        offer = _find_offer(feed_root, 101)
        assert offer is not None
        assert offer.findtext("currencyId") == "RUB"

    def test_offer_101_category_id(self, feed_root: ET.Element) -> None:
        offer = _find_offer(feed_root, 101)
        assert offer is not None
        assert offer.findtext("categoryId") == "1"

    def test_offer_101_picture(self, feed_root: ET.Element) -> None:
        offer = _find_offer(feed_root, 101)
        assert offer is not None
        assert offer.findtext("picture") == "https://example.test/media/tea-101.jpg"


class TestSpecialCharacters:
    """Spec §10 — спецсимволы не должны ломать XML."""

    def test_feed_xml_is_parseable_with_special_chars(self, feed_xml: str) -> None:
        ET.fromstring(feed_xml)

    def test_offer_101_name_roundtrip(self, feed_root: ET.Element) -> None:
        # после парсинга текст должен совпадать с исходной строкой
        offer = _find_offer(feed_root, 101)
        assert offer is not None
        name_el = offer.find("name")
        assert name_el is not None
        assert name_el.text == 'Чай "Лес & травы" <сбор №1>'

    def test_offer_101_description_roundtrip(self, feed_root: ET.Element) -> None:
        offer = _find_offer(feed_root, 101)
        assert offer is not None
        desc_el = offer.find("description")
        assert desc_el is not None
        assert desc_el.text == "Вкус: мята & чабрец > классический чай"

    def test_ampersand_not_raw_in_xml_string(self, feed_xml: str) -> None:
        # голый & (не часть entity-ссылки) не должен присутствовать в документе
        raw_ampersands = re.findall(r"&(?!(?:amp|lt|gt|quot|apos|#\d+|#x[\da-fA-F]+);)", feed_xml)
        assert raw_ampersands == [], f"Unescaped & found: {raw_ampersands}"


class TestDescriptionOmission:
    """Spec §11 — пустое описание не выводится."""

    def test_offer_107_no_description_element(self, feed_root: ET.Element) -> None:
        offer = _find_offer(feed_root, 107)
        assert offer is not None
        assert offer.find("description") is None

    def test_offer_101_description_present(self, feed_root: ET.Element) -> None:
        offer = _find_offer(feed_root, 101)
        assert offer is not None
        assert offer.find("description") is not None

    def test_offer_102_description_present(self, feed_root: ET.Element) -> None:
        offer = _find_offer(feed_root, 102)
        assert offer is not None
        assert offer.find("description") is not None


class TestEdgeCases:
    """Граничные случаи и пустые входные данные."""

    def test_empty_products_returns_valid_xml(self) -> None:
        result = build_yml([], CATEGORIES, GENERATED_AT)
        root = ET.fromstring(result)
        assert root.find(".//offers") is not None
        assert root.findall(".//offer") == []

    def test_all_inactive_products_returns_empty_offers(self) -> None:
        inactive = [dict(p, is_active=False) for p in PRODUCTS]
        result = build_yml(inactive, CATEGORIES, GENERATED_AT)
        root = ET.fromstring(result)
        assert root.findall(".//offer") == []

    def test_empty_categories_returns_valid_xml(self) -> None:
        result = build_yml([], [], GENERATED_AT)
        ET.fromstring(result)

    def test_single_eligible_product(self) -> None:
        products = [PRODUCTS[0]]  # product 101
        result = build_yml(products, CATEGORIES, GENERATED_AT)
        root = ET.fromstring(result)
        assert _offer_ids(root) == [101]

    def test_parse_price_none_input(self) -> None:
        assert parse_price(None) is None

    def test_parse_price_empty_string(self) -> None:
        assert parse_price("") is None

    def test_parse_price_non_numeric(self) -> None:
        assert parse_price("abc") is None

    def test_parse_price_valid(self) -> None:
        assert parse_price("490.00") == Decimal("490.00")

    def test_build_active_category_index_filters_inactive(self) -> None:
        ids = build_active_category_index(CATEGORIES)
        assert 3 not in ids
        assert {1, 2}.issubset(ids)
