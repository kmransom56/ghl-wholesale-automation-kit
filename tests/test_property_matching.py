import pytest
from datetime import date, timedelta
from unittest.mock import patch

from src.models.schemas import BuyerModel, PropertyModel
from src.workflows.property_matching import PropertyMatcher


@pytest.fixture
def base_buyer():
    return BuyerModel(
        name="Test Buyer",
        email="test@example.com",
        phone="+12345678901",
        target_zip_codes=["30301"],
        target_county="Fulton",
        property_type_preference=["SFR"],
        avg_purchase_price=100000.0,
        last_purchase_date=date.today(),
        purchase_frequency=15,
    )


@pytest.fixture
def base_property():
    return PropertyModel(
        address="123 Test St",
        zip_code="30301",
        county="Fulton",
        price=100000.0,
        property_type="SFR",
    )


def test_zip_match_exact(base_buyer, base_property):
    matcher = PropertyMatcher()
    match = matcher.calculate_match_score(base_buyer, base_property)
    assert match.breakdown["zip_match"] == 40
    assert match.confidence == "High"
    assert match.is_qualified is True


def test_zip_match_county(base_buyer, base_property):
    base_property.zip_code = "30302"  # Not in target
    matcher = PropertyMatcher()
    match = matcher.calculate_match_score(base_buyer, base_property)
    assert match.breakdown["zip_match"] == 25


@patch("src.workflows.property_matching.haversine_miles")
def test_zip_match_distance(mock_haversine, base_buyer, base_property):
    base_property.zip_code = "30302"
    base_property.county = "DeKalb"
    mock_haversine.return_value = 4.0

    matcher = PropertyMatcher()
    match = matcher.calculate_match_score(base_buyer, base_property)
    assert match.breakdown["zip_match"] == 15

    mock_haversine.return_value = 6.0
    match = matcher.calculate_match_score(base_buyer, base_property)
    assert match.breakdown["zip_match"] == 0


def test_property_type_exact(base_buyer, base_property):
    matcher = PropertyMatcher()
    match = matcher.calculate_match_score(base_buyer, base_property)
    assert match.breakdown["property_type_match"] == 30


def test_property_type_similar_multifamily(base_buyer, base_property):
    base_buyer.property_type_preference = ["Multi-Family"]
    base_property.property_type = "Duplex"
    matcher = PropertyMatcher()
    match = matcher.calculate_match_score(base_buyer, base_property)
    assert match.breakdown["property_type_match"] == 20


def test_property_type_similar_attached(base_buyer, base_property):
    base_buyer.property_type_preference = ["Condo"]
    base_property.property_type = "Townhouse"
    matcher = PropertyMatcher()
    match = matcher.calculate_match_score(base_buyer, base_property)
    assert match.breakdown["property_type_match"] == 20


def test_property_type_dissimilar(base_buyer, base_property):
    base_buyer.property_type_preference = ["SFR"]
    base_property.property_type = "Commercial"
    matcher = PropertyMatcher()
    match = matcher.calculate_match_score(base_buyer, base_property)
    assert match.breakdown["property_type_match"] == 0


def test_price_alignment_guard_clause_ck14(base_buyer, base_property):
    matcher = PropertyMatcher()
    base_buyer.avg_purchase_price = 0
    match = matcher.calculate_match_score(base_buyer, base_property)
    assert match.breakdown["price_alignment"] == 0

    base_buyer.avg_purchase_price = 100000
    base_property.price = -100
    match = matcher.calculate_match_score(base_buyer, base_property)
    assert match.breakdown["price_alignment"] == 0


def test_price_alignment_tiers(base_buyer, base_property):
    matcher = PropertyMatcher()
    base_buyer.avg_purchase_price = 100000

    # 20 pts: 0.80 - 1.20
    base_property.price = 120000
    assert (
        matcher.calculate_match_score(base_buyer, base_property).breakdown[
            "price_alignment"
        ]
        == 20
    )

    # 12 pts: 0.70 - 1.30
    base_property.price = 130000
    assert (
        matcher.calculate_match_score(base_buyer, base_property).breakdown[
            "price_alignment"
        ]
        == 12
    )

    # 6 pts: 0.50 - 1.50
    base_property.price = 150000
    assert (
        matcher.calculate_match_score(base_buyer, base_property).breakdown[
            "price_alignment"
        ]
        == 6
    )

    # 0 pts: > 1.50 or < 0.50
    base_property.price = 160000
    assert (
        matcher.calculate_match_score(base_buyer, base_property).breakdown[
            "price_alignment"
        ]
        == 0
    )
    base_property.price = 30000
    assert (
        matcher.calculate_match_score(base_buyer, base_property).breakdown[
            "price_alignment"
        ]
        == 0
    )


def test_recency_ck9(base_buyer, base_property):
    matcher = PropertyMatcher()
    today = date.today()

    # 10 pts: < 180 days AND >= 12 frequency
    base_buyer.last_purchase_date = today - timedelta(days=100)
    base_buyer.purchase_frequency = 12
    assert (
        matcher.calculate_match_score(base_buyer, base_property).breakdown[
            "recency"
        ]  # noqa: E501
        == 10
    )

    # 6 pts: < 365 days
    base_buyer.last_purchase_date = today - timedelta(days=200)
    assert (
        matcher.calculate_match_score(base_buyer, base_property).breakdown[
            "recency"
        ]  # noqa: E501
        == 6
    )

    # 3 pts: < 730 days
    base_buyer.last_purchase_date = today - timedelta(days=400)
    assert (
        matcher.calculate_match_score(base_buyer, base_property).breakdown[
            "recency"
        ]  # noqa: E501
        == 3
    )

    # 0 pts: > 730 days
    base_buyer.last_purchase_date = today - timedelta(days=800)
    assert (
        matcher.calculate_match_score(base_buyer, base_property).breakdown[
            "recency"
        ]  # noqa: E501
        == 0
    )

    # 0 pts: No date
    base_buyer.last_purchase_date = None
    assert (
        matcher.calculate_match_score(base_buyer, base_property).breakdown[
            "recency"
        ]  # noqa: E501
        == 0
    )


def test_confidence_levels(base_buyer, base_property):
    matcher = PropertyMatcher()

    # Base fixtures: Total = 100 -> High
    match = matcher.calculate_match_score(base_buyer, base_property)
    assert match.confidence == "High"
    assert match.is_qualified is True

    # Medium check (70-79)
    # zip=40, type=20 (similar), price=12 (1.3 ratio), recency=3 (<730)
    # Total = 40 + 20 + 12 + 3 = 75
    base_buyer.property_type_preference = ["Multi-Family"]
    base_property.property_type = "Duplex"
    base_property.price = 130000
    base_buyer.last_purchase_date = date.today() - timedelta(days=400)
    match = matcher.calculate_match_score(base_buyer, base_property)
    assert match.match_score == 75
    assert match.confidence == "Medium"
    assert match.is_qualified is True

    # Low check (<70)
    base_property.price = 170000  # price = 0 pts
    match = matcher.calculate_match_score(base_buyer, base_property)
    assert match.match_score == 63
    assert match.confidence == "Low"
    assert match.is_qualified is False
