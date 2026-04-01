"""
Tests for FuelCollector.

Two kinds of tests here, which is a useful pattern to understand:

  Unit test  — tests one function in isolation, no network, no DB.
               Fast, always deterministic.

  Integration test — tests the full collect() method with a fake HTTP server
               (using httpx respx or pytest-httpx).  Still no real network.

For now we focus on unit tests for _parse_record, which is the most logic-
heavy part and easy to test without any infrastructure.
"""

from datetime import timezone

import pytest

from prixwatch.collectors.fuel import FuelCollector, FUEL_PRODUCTS
from prixwatch.models.price_observation import DataSource


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------
@pytest.fixture()
def collector() -> FuelCollector:
    """A FuelCollector instance reused across tests in this file."""
    return FuelCollector()


def _make_record(**overrides) -> dict:
    """
    Build a minimal valid API record.
    Pass keyword arguments to override any field.
    """
    base = {
        "id": "12345",
        "nom": "Station Test",
        "marque": "TotalEnergies",
        "ville": "Paris",
        "cp": "75001",
        "geom": {
            "lat": 48.8566,
            "lon": 2.3522,
        },
        "prix": [
            {"@nom": "SP95", "@valeur": "1.899", "@maj": "2024-01-15T10:00:00+00:00"},
            {"@nom": "Gazole", "@valeur": "1.750", "@maj": "2024-01-15T10:00:00+00:00"},
        ],
    }
    return base | overrides


# ---------------------------------------------------------------------------
# _parse_record — happy path
# ---------------------------------------------------------------------------
def test_parse_record_returns_one_price_per_fuel(collector: FuelCollector):
    """A record with 2 known fuels should produce 2 CollectedPrice objects."""
    prices = collector._parse_record(_make_record())
    assert len(prices) == 2


def test_parse_record_price_value(collector: FuelCollector):
    """The parsed price should match the raw value from the record."""
    prices = collector._parse_record(_make_record())
    sp95 = next(p for p in prices if p.product_external_id == "fuel_SP95")
    assert sp95.price == pytest.approx(1.899)


def test_parse_record_store_fields(collector: FuelCollector):
    """Store metadata should be copied from the record."""
    prices = collector._parse_record(_make_record())
    p = prices[0]
    assert p.store_external_id == "fuel_12345"
    assert p.store_name == "Station Test"
    assert p.store_brand == "TotalEnergies"
    assert p.store_city == "Paris"
    assert p.store_postal_code == "75001"
    assert p.store_lat == pytest.approx(48.8566)
    assert p.store_lng == pytest.approx(2.3522)


def test_parse_record_product_fields(collector: FuelCollector):
    """Product name and category should come from the FUEL_PRODUCTS mapping."""
    prices = collector._parse_record(_make_record())
    sp95 = next(p for p in prices if p.product_external_id == "fuel_SP95")
    expected_name, expected_category = FUEL_PRODUCTS["SP95"]
    assert sp95.product_name == expected_name
    assert sp95.product_category == expected_category
    assert sp95.product_unit == "L"


def test_parse_record_observed_at_parsed_from_maj(collector: FuelCollector):
    """observed_at should be parsed from the @maj field when present."""
    prices = collector._parse_record(_make_record())
    sp95 = next(p for p in prices if p.product_external_id == "fuel_SP95")
    assert sp95.observed_at.year == 2024
    assert sp95.observed_at.tzinfo is not None  # must be timezone-aware


def test_parse_record_source_is_api(collector: FuelCollector):
    prices = collector._parse_record(_make_record())
    assert all(p.source == DataSource.API for p in prices)


# ---------------------------------------------------------------------------
# _parse_record — edge cases / bad data
# ---------------------------------------------------------------------------
def test_parse_record_missing_id_returns_empty(collector: FuelCollector):
    """Records without an id are invalid and should be skipped."""
    prices = collector._parse_record(_make_record(id=""))
    assert prices == []


def test_parse_record_unknown_fuel_skipped(collector: FuelCollector):
    """Fuel codes not in FUEL_PRODUCTS should be silently ignored."""
    record = _make_record(prix=[{"@nom": "HydrogeneXX", "@valeur": "9.99"}])
    prices = collector._parse_record(record)
    assert prices == []


def test_parse_record_missing_price_skipped(collector: FuelCollector):
    """A fuel entry with no price value should be skipped."""
    record = _make_record(prix=[{"@nom": "SP95", "@valeur": None}])
    prices = collector._parse_record(record)
    assert prices == []


def test_parse_record_comma_decimal_price(collector: FuelCollector):
    """Some stations send prices with a comma as the decimal separator."""
    record = _make_record(prix=[{"@nom": "SP95", "@valeur": "1,899"}])
    prices = collector._parse_record(record)
    assert len(prices) == 1
    assert prices[0].price == pytest.approx(1.899)


def test_parse_record_fallback_station_name(collector: FuelCollector):
    """When nom is missing the name should fall back to 'Station <id>'."""
    record = _make_record(nom=None, prix=[{"@nom": "SP95", "@valeur": "1.9"}])
    prices = collector._parse_record(record)
    assert prices[0].store_name == "Station 12345"


def test_parse_record_invalid_date_falls_back_to_now(collector: FuelCollector):
    """An unparseable @maj should not crash — observed_at falls back to now."""
    record = _make_record(
        prix=[{"@nom": "SP95", "@valeur": "1.9", "@maj": "not-a-date"}]
    )
    prices = collector._parse_record(record)
    assert len(prices) == 1
    # We can't assert the exact time but it must be timezone-aware
    assert prices[0].observed_at.tzinfo == timezone.utc


def test_parse_record_no_prix_field(collector: FuelCollector):
    """A record without any prix entries should return an empty list."""
    prices = collector._parse_record(_make_record(prix=[]))
    assert prices == []
