import pytest
from datetime import datetime
from pydantic import ValidationError
from src.models.schemas import (
    BuyerModel,
    PropertyModel,
    MatchModel,
    OpportunityResult,
    SummaryMetricsModel,
)


def test_buyer_model_valid():
    buyer = BuyerModel(
        name="John Doe",
        email="john.doe@example.com",
        phone="+14045551234",
        target_zip_codes=["30303"],
        avg_purchase_price=200000.0,
    )
    assert buyer.name == "John Doe"
    assert buyer.email == "john.doe@example.com"
    assert buyer.phone == "+14045551234"
    assert buyer.avg_purchase_price == 200000.0


def test_buyer_model_invalid_email():
    with pytest.raises(ValidationError):
        BuyerModel(
            name="John Doe",
            email="invalid-email",
            phone="+14045551234",
        )


def test_buyer_model_invalid_phone():
    with pytest.raises(ValidationError):
        BuyerModel(
            name="John Doe",
            email="john.doe@example.com",
            phone="not a phone",
        )


def test_buyer_model_negative_price():
    with pytest.raises(ValidationError):
        BuyerModel(
            name="John Doe",
            email="john.doe@example.com",
            phone="+14045551234",
            avg_purchase_price=-1000.0,
        )


def test_buyer_model_phone_formatting():
    buyer = BuyerModel(
        name="John Doe",
        email="john.doe@example.com",
        phone="404-555-1234",
    )
    assert buyer.phone == "+14045551234"


def test_property_model_valid():
    prop = PropertyModel(
        address="123 Main St",
        zip_code="30303",
        price=150000.0,
    )
    assert prop.address == "123 Main St"
    assert prop.price == 150000.0
    assert prop.city == "Atlanta"
    assert prop.data_source == "DealDriven"


def test_property_model_custom_source():
    prop = PropertyModel(
        address="456 Elm St",
        zip_code="30303",
        price=200000.0,
        data_source="PropWire",
    )
    assert prop.data_source == "PropWire"


def test_property_model_negative_price():
    with pytest.raises(ValidationError):
        PropertyModel(
            address="123 Main St",
            zip_code="30303",
            price=-100.0,
        )


def test_match_model_valid():
    buyer = BuyerModel(
        name="John Doe", email="john@example.com", phone="+14045551234"
    )  # noqa: E501
    prop = PropertyModel(
        address="123 Main St",
        zip_code="30303",
        price=150000.0,
    )
    match = MatchModel(
        buyer=buyer,
        property=prop,
        match_score=85,
        confidence="High",
        is_qualified=True,
        breakdown={"zip": 40, "price": 20},
    )
    assert match.match_score == 85
    assert match.confidence == "High"
    assert match.is_qualified is True


def test_opportunity_result_valid():
    result = OpportunityResult(
        opportunity_id="opp_123",
        contact_id="cont_123",
        property_address="123 Main St",
        match_score=90,
        monetary_value=150000.0,
        assigned_rep="Fulton Central",
        slack_notified=True,
        email_notified=True,
    )
    assert result.opportunity_id == "opp_123"
    assert result.monetary_value == 150000.0


def test_summary_metrics_model_valid():
    summary = SummaryMetricsModel(
        run_timestamp=datetime.now(),
        total_buyers_evaluated=100,
        hot_buyers_selected=10,
        total_properties_ingested=300,
        pairs_evaluated=3000,
        qualified_matches_count=5,
        avg_match_score=82.5,
        top_10_matches=[],
    )
    assert summary.total_buyers_evaluated == 100
    assert summary.hot_buyers_selected == 10
