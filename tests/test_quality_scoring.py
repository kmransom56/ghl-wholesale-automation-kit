# flake8: noqa: E501
"""Unit tests for investor quality scoring."""

import pytest
from datetime import date, timedelta

from src.workflows.quality_scoring import InvestorScorer
from src.models.schemas import BuyerModel


class TestInvestorScorer:
    @pytest.fixture
    def scorer(self) -> InvestorScorer:
        return InvestorScorer()

    def test_legacy_score_adapter(self, scorer: InvestorScorer) -> None:
        investor = {
            "cash_available": 750000,
            "deals_per_year": 12,
            "min_property_price": 100000,
            "max_property_price": 500000,
            "current_property_price": 300000,
        }
        result = scorer.calculate_legacy_score(investor)
        assert result["score"] >= 80
        assert result["tier"] == "Gold"

    def test_calculate_ts3_score(self, scorer: InvestorScorer) -> None:
        fixed_date = date(2025, 1, 1)
        # Max score with boundary 30 days
        buyer = BuyerModel(
            name="Alpha Corp LLC",
            email="test@test.com",
            phone="+14048675309",
            last_purchase_date=fixed_date - timedelta(days=30),
            purchases_in_area_count=6,
            avg_purchase_price=100000,
            purchase_frequency=12,
        )
        score = scorer.calculate_ts3_score(
            buyer, target_property_price=105000, as_of_date=fixed_date
        )
        assert score == 30 + 25 + 25 + 15 + 5  # 100

        # Mid score with 31 days (should be 20 pts)
        buyer2 = BuyerModel(
            name="John Doe",
            email="test@test.com",
            phone="+14048675309",
            last_purchase_date=fixed_date - timedelta(days=31),  # 20
            purchases_in_area_count=3,  # 15
            avg_purchase_price=100000,
            purchase_frequency=5,  # 10
        )
        score2 = scorer.calculate_ts3_score(
            buyer2, target_property_price=115000, as_of_date=fixed_date
        )
        assert score2 == 20 + 15 + 15 + 10 + 2  # 62

        # Low score
        buyer3 = BuyerModel(
            name="Unknown",
            email="test@test.com",
            phone="+14048675309",
            last_purchase_date=fixed_date - timedelta(days=200),  # 0
            purchases_in_area_count=0,  # 0
            avg_purchase_price=100000,
            purchase_frequency=0,  # 0
        )
        score3 = scorer.calculate_ts3_score(
            buyer3, target_property_price=150000, as_of_date=fixed_date
        )
        assert score3 == 0

    def test_select_top_n_per_zip(self, scorer: InvestorScorer) -> None:
        today = date.today()
        buyers = []
        for i in range(15):
            buyers.append(
                BuyerModel(
                    contact_id=str(i),
                    name=f"Buyer {i}",
                    email=f"buyer{i}@test.com",
                    phone="+14048675309",
                    target_zip_codes=["30303", "30301"],
                    buyer_quality_score=i,
                    last_purchase_date=today - timedelta(days=i),
                )
            )

        # Also add some in other zip
        buyers.append(
            BuyerModel(
                contact_id="99",
                name="Buyer 99",
                email="buyer99@test.com",
                phone="+14048675309",
                target_zip_codes=["30302"],
                buyer_quality_score=100,
            )
        )

        result = scorer.select_top_n_per_zip(buyers, n=10)
        assert "30303" in result
        assert len(result["30303"]) == 10
        assert result["30303"][0].buyer_quality_score == 14

        assert "30302" in result
        assert len(result["30302"]) == 1

    def test_tie_breaking(self, scorer: InvestorScorer) -> None:
        b1 = BuyerModel(
            contact_id="1",
            name="B1",
            email="b1@test.com",
            phone="+14048675309",
            target_zip_codes=["11111"],
            buyer_quality_score=50,
            last_purchase_date=date(2023, 1, 1),
        )
        b2 = BuyerModel(
            contact_id="2",
            name="B2",
            email="b2@test.com",
            phone="+14048675309",
            target_zip_codes=["11111"],
            buyer_quality_score=50,
            last_purchase_date=date(2023, 2, 1),
        )
        b3 = BuyerModel(
            contact_id="3",
            name="B3",
            email="b3@test.com",
            phone="+14048675309",
            target_zip_codes=["11111"],
            buyer_quality_score=50,
            last_purchase_date=date(2023, 2, 1),
        )
        # b2 and b3 have same score and date. b3 has higher contact_id so reversed it should come first.
        # reverse=True on contact_id "3" > "2".

        result = scorer.select_top_n_per_zip([b1, b2, b3], n=10)
        assert result["11111"][0].contact_id == "3"
        assert result["11111"][1].contact_id == "2"
        assert result["11111"][2].contact_id == "1"
