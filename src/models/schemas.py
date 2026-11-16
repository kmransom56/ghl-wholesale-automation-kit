from typing import Optional, List, Dict
from datetime import date, datetime
from pydantic import BaseModel, EmailStr, Field, field_validator
import phonenumbers


class BuyerModel(BaseModel):
    contact_id: Optional[str] = None
    name: str
    email: EmailStr
    phone: str
    target_zip_codes: List[str] = Field(default_factory=list)
    target_county: str = "Fulton"
    property_type_preference: List[str] = Field(
        default_factory=lambda: ["SFR"]
    )  # noqa: E501
    avg_purchase_price: float = Field(default=0.0, ge=0.0)
    buy_box_min_price: float = Field(default=0.0, ge=0.0)
    buy_box_max_price: float = Field(default=0.0, ge=0.0)
    last_purchase_date: Optional[date] = None
    purchase_frequency: int = 0
    purchases_in_area_count: int = 0
    buyer_quality_score: int = 0
    is_qualified: bool = False
    is_hot_buyer: bool = False

    @field_validator("phone")
    @classmethod
    def validate_phone(cls, v: str) -> str:
        try:
            parsed = phonenumbers.parse(v, "US")
            if not phonenumbers.is_valid_number(parsed):
                raise ValueError("Invalid phone number")
            return phonenumbers.format_number(
                parsed, phonenumbers.PhoneNumberFormat.E164
            )
        except phonenumbers.NumberParseException:
            raise ValueError("Invalid phone number format")


class PropertyModel(BaseModel):
    property_id: Optional[str] = None
    address: str
    city: str = "Atlanta"
    state: str = "GA"
    zip_code: str
    county: str = "Fulton"
    price: float = Field(..., ge=0.0)
    estimated_arv: float = Field(default=0.0, ge=0.0)
    repair_costs: float = Field(default=0.0, ge=0.0)
    property_type: str = "SFR"
    beds: Optional[int] = None
    baths: Optional[float] = None
    sqft: Optional[int] = None
    latitude: Optional[float] = None
    longitude: Optional[float] = None
    data_source: str = "DealDriven"


class MatchModel(BaseModel):
    buyer: BuyerModel
    property: PropertyModel
    match_score: int
    confidence: str
    is_qualified: bool
    breakdown: Dict[str, int]


class OpportunityResult(BaseModel):
    opportunity_id: str
    contact_id: str
    property_address: str
    match_score: int
    monetary_value: float = Field(..., ge=0.0)
    assigned_rep: str
    slack_notified: bool
    email_notified: bool


class SummaryMetricsModel(BaseModel):
    run_timestamp: datetime
    total_buyers_evaluated: int
    hot_buyers_selected: int
    total_properties_ingested: int
    pairs_evaluated: int
    qualified_matches_count: int
    avg_match_score: float
    top_10_matches: List[MatchModel]
