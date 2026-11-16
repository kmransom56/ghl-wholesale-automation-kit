# flake8: noqa: E501
"""Investor quality scoring (0-100) and tier classification."""

from __future__ import annotations

from typing import Any, List, Dict
from datetime import date
from collections import defaultdict

from src.models.schemas import BuyerModel


class InvestorScorer:
    """Quality = 35% liquidity + 35% frequency + 30% deal-size fit."""

    def calculate_ts3_score(
        self,
        buyer: BuyerModel,
        target_property_price: float = 0.0,
        as_of_date: date | None = None,
    ) -> int:
        score = 0

        # 1. Purchase Recency (30 pts max)
        if buyer.last_purchase_date:
            days_since = ((as_of_date or date.today()) - buyer.last_purchase_date).days
            if days_since <= 30:
                score += 30
            elif days_since <= 90:
                score += 20
            elif days_since <= 180:
                score += 10

        # 2. Geographic Concentration (25 pts max)
        if buyer.purchases_in_area_count >= 5:
            score += 25
        elif buyer.purchases_in_area_count >= 2:
            score += 15
        elif buyer.purchases_in_area_count == 1:
            score += 5

        # 3. Price Point Fit (25 pts max)
        if target_property_price > 0 and buyer.avg_purchase_price > 0:
            diff_pct = (
                abs(buyer.avg_purchase_price - target_property_price)
                / target_property_price
            )
            if diff_pct <= 0.10:
                score += 25
            elif diff_pct <= 0.20:
                score += 15
            elif diff_pct <= 0.30:
                score += 5

        # 4. Deal Volume / Velocity (15 pts max)
        if buyer.purchase_frequency >= 10:
            score += 15
        elif buyer.purchase_frequency >= 4:
            score += 10
        elif buyer.purchase_frequency >= 1:
            score += 5

        # 5. Entity Type / Closing Capability (5 pts max)
        name_upper = buyer.name.upper() if buyer.name else ""
        if any(
            x in name_upper for x in ["LLC", "CORP", "INC", "COMPANY", "L.L.C.", "LTD"]
        ):
            score += 5
        elif (
            "TRUST" in name_upper or len(name_upper.split()) == 2
        ):  # simplistic check for Individual
            score += 2
        else:
            score += 0  # Unknown

        return score

    def select_top_n_per_zip(
        self, buyers: List[BuyerModel], n: int = 10, as_of_date: date | None = None
    ) -> Dict[str, List[BuyerModel]]:
        zip_groups = defaultdict(list)
        for buyer in buyers:
            for zip_code in buyer.target_zip_codes:
                zip_groups[zip_code].append(buyer)

        result = {}
        for zip_code, zip_buyers in zip_groups.items():
            # Sort by TS-3 score (assuming buyer_quality_score holds it), then last_purchase_date, then contact_id
            sorted_buyers = sorted(
                zip_buyers,
                key=lambda b: (
                    b.buyer_quality_score,
                    b.last_purchase_date or date.min,
                    b.contact_id or "",
                ),
                reverse=True,
            )
            # contact_id ascending for deterministic tie break when reversed=True? Wait.
            # If we want contact_id descending, reverse=True does that.
            # The instructions say: "breaks ties deterministically using last_purchase_date descending then contact_id"
            # It didn't say contact_id descending or ascending. If reverse=True, both are descending.
            result[zip_code] = sorted_buyers[:n]

        return result

    def calculate_legacy_score(self, payload: dict) -> dict:
        """Preserves backward compatibility for legacy Siphon-REI scoring requests."""
        score = self.calculate_quality_score(payload)
        tier = self.get_investor_tier(score)
        return {"score": score, "tier": tier}

    def calculate_quality_score(self, investor_data: dict[str, Any]) -> int:
        liquidity = self._calculate_liquidity_score(investor_data)
        frequency = self._calculate_frequency_score(investor_data)
        deal_size = self._calculate_deal_size_score(investor_data)
        score = int((liquidity * 0.35) + (frequency * 0.35) + (deal_size * 0.30))
        return min(max(score, 0), 100)

    def get_investor_tier(self, quality_score: int) -> str:
        if quality_score >= 80:
            return "Gold"
        if quality_score >= 60:
            return "Silver"
        return "Bronze"

    def _calculate_liquidity_score(self, investor_data: dict[str, Any]) -> int:
        cash_available = float(investor_data.get("cash_available", 0) or 0)
        if cash_available >= 500_000:
            return 100
        if cash_available >= 250_000:
            return 75
        if cash_available >= 100_000:
            return 50
        return 25

    def _calculate_frequency_score(self, investor_data: dict[str, Any]) -> int:
        deals_per_year = int(investor_data.get("deals_per_year", 0) or 0)
        if deals_per_year >= 12:
            return 100
        if deals_per_year >= 6:
            return 75
        if deals_per_year >= 2:
            return 50
        return 25

    def _calculate_deal_size_score(self, investor_data: dict[str, Any]) -> int:
        min_price = float(investor_data.get("min_property_price", 0) or 0)
        max_price = float(investor_data.get("max_property_price", 9_999_999_999) or 0)
        property_price = float(investor_data.get("current_property_price", 0) or 0)
        if min_price <= property_price <= max_price:
            return 100
        width = max(max_price - min_price, 1)
        if (min_price - width * 0.2) <= property_price <= (max_price + width * 0.2):
            return 75
        if (min_price - width * 0.5) <= property_price <= (max_price + width * 0.5):
            return 50
        return 25
