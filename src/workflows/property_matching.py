"""Match wholesale properties to investor profiles."""

from __future__ import annotations

from typing import Any

from src.models.schemas import BuyerModel, PropertyModel, MatchModel
from src.utils.comp_geo import haversine_miles


class PropertyMatcher:
    def calculate_match_score(
        self, buyer: BuyerModel, property: PropertyModel
    ) -> MatchModel:
        zip_score = self._score_zip(buyer, property)
        type_score = self._score_type(buyer, property)
        price_score = self._score_price(buyer, property)
        recency_score = self._score_recency(buyer)

        total_score = zip_score + type_score + price_score + recency_score
        is_qualified = total_score >= 75

        if total_score >= 80:
            confidence = "High"
        elif 70 <= total_score <= 79:
            confidence = "Medium"
        else:
            confidence = "Low"

        breakdown = {
            "zip_match": zip_score,
            "property_type_match": type_score,
            "price_alignment": price_score,
            "recency": recency_score,
        }

        return MatchModel(
            buyer=buyer,
            property=property,
            match_score=total_score,
            confidence=confidence,
            is_qualified=is_qualified,
            breakdown=breakdown,
        )

    def _score_zip(self, buyer: BuyerModel, property: PropertyModel) -> int:
        # Exact target zip match
        if property.zip_code in buyer.target_zip_codes:
            return 40
        # Same county non-target zip
        if property.county == buyer.target_county:
            return 25
        # Haversine distance < 5 miles
        # Check if buyer has latitude/longitude, else default to None
        buyer_lat = getattr(buyer, "latitude", None)
        buyer_lon = getattr(buyer, "longitude", None)
        prop_lat = getattr(property, "latitude", None)
        prop_lon = getattr(property, "longitude", None)

        dist = haversine_miles(buyer_lat, buyer_lon, prop_lat, prop_lon)
        if dist < 5.0:
            return 15

        return 0

    def _score_type(self, buyer: BuyerModel, property: PropertyModel) -> int:
        prop_type = property.property_type
        prefs = buyer.property_type_preference

        multi_family_cluster = {
            "Multi-Family",
            "Duplex",
            "Triplex",
            "Quadplex",
            "2-4 units",
        }
        attached_sfr_cluster = {
            "Townhouse",
            "Condo",
            "Patio Home",
            "Attached SFR",
        }

        # Exact match
        if prop_type in prefs:
            return 30

        # Similar property type match
        # Check if they share the same cluster
        for pref in prefs:
            if (
                prop_type in multi_family_cluster and pref in multi_family_cluster
            ):  # noqa: E501
                return 20
            if (
                prop_type in attached_sfr_cluster and pref in attached_sfr_cluster
            ):  # noqa: E501
                return 20

        return 0

    def _score_price(self, buyer: BuyerModel, property: PropertyModel) -> int:
        if buyer.avg_purchase_price <= 0 or property.price < 0:
            return 0

        ratio = property.price / buyer.avg_purchase_price

        if 0.80 <= ratio <= 1.20:
            return 20
        elif 0.70 <= ratio <= 1.30:
            return 12
        elif 0.50 <= ratio <= 1.50:
            return 6
        else:
            return 0

    def _score_recency(self, buyer: BuyerModel) -> int:
        if not buyer.last_purchase_date:
            return 0

        from datetime import date

        today = date.today()
        delta_days = (today - buyer.last_purchase_date).days

        if delta_days < 180 and buyer.purchase_frequency >= 12:
            return 10
        elif delta_days < 365:
            return 6
        elif delta_days < 730:
            return 3
        else:
            return 0

    def match_property_to_investors(
        self, property_data: dict[str, Any], investors: list[dict[str, Any]]
    ) -> list[tuple[dict[str, Any], int]]:
        matches: list[tuple[dict[str, Any], int]] = []
        for investor in investors:
            score = self._calculate_dict_match_score(property_data, investor)
            if score > 0:
                matches.append((investor, score))
        return sorted(matches, key=lambda item: item[1], reverse=True)

    def _calculate_dict_match_score(
        self, property_data: dict[str, Any], investor: dict[str, Any]
    ) -> int:
        price = float(property_data.get("after_repair_value", 0) or 0)
        price_match = self._score_price_match(price, investor)
        cash_match = self._score_cash_match(
            float(investor.get("cash_available", 0) or 0), property_data
        )
        type_match = self._score_type_match(property_data, investor)
        location_match = self._score_location_match(property_data, investor)
        score = int(
            (price_match * 0.35)
            + (cash_match * 0.30)
            + (type_match * 0.20)
            + (location_match * 0.15)
        )
        return min(max(score, 0), 100)

    def _score_price_match(
        self, property_price: float, investor: dict[str, Any]
    ) -> int:
        min_price = float(investor.get("min_property_price", 0) or 0)
        max_price = float(
            investor.get("max_property_price", 9_999_999_999) or 0
        )
        if min_price <= property_price <= max_price:
            return 100
        if (min_price * 0.8) <= property_price <= (max_price * 1.2):
            return 75
        if (min_price * 0.5) <= property_price <= (max_price * 1.5):
            return 50
        return 0

    def _score_cash_match(
        self, investor_cash: float, property_data: dict[str, Any]
    ) -> int:
        arv = float(property_data.get("after_repair_value", 0) or 0)
        repairs = float(property_data.get("repair_costs", 0) or 0)
        total_needed = arv + repairs
        if investor_cash >= total_needed:
            return 100
        if investor_cash >= total_needed * 0.8:
            return 75
        if investor_cash >= total_needed * 0.5:
            return 50
        return 0

    def _score_type_match(
        self, property_data: dict[str, Any], investor: dict[str, Any]
    ) -> int:
        preferred = investor.get("preferred_property_types", []) or []
        prop_type = property_data.get("property_type", "")
        if not preferred:
            return 50
        return 100 if prop_type in preferred else 0

    def _score_location_match(
        self, property_data: dict[str, Any], investor: dict[str, Any]
    ) -> int:
        markets = investor.get("target_markets", []) or []
        market = property_data.get("market", "")
        if not markets:
            return 50
        return 100 if market in markets else 0
