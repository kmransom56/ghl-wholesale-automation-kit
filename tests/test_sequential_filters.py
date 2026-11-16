from datetime import date, timedelta
from src.integrations.dealdriven_scraper import DealDrivenScraper
from src.models.schemas import BuyerModel


def test_filter_qualified_buyers():
    scraper = DealDrivenScraper()
    today = date.today()
    recent_date = (today - timedelta(days=100)).isoformat()
    old_date = (today - timedelta(days=400)).isoformat()

    valid_buyer = {
        "name": "John Doe",
        "email": "john@example.com",
        "phone": "4045551234",
        "target_county": "Fulton",
        "target_zip_codes": [],
        "property_type_preference": ["SFR"],
        "last_purchase_date": recent_date,
        "purchases_in_area_count": 2,
    }

    # Test 1: Valid
    res = scraper.filter_qualified_buyers([valid_buyer])
    assert len(res) == 1
    assert isinstance(res[0], BuyerModel)
    assert res[0].is_qualified is True

    # Test 2: Inactive Cash Buyer (purchase > 365 days)
    b2 = valid_buyer.copy()
    b2["last_purchase_date"] = old_date
    assert len(scraper.filter_qualified_buyers([b2])) == 0

    # Test 3: Not Fulton County
    b3 = valid_buyer.copy()
    b3["target_county"] = "Cobb"
    b3["target_zip_codes"] = ["30000"]  # Not Fulton zip
    b3["target_zip_codes"] = []
    assert len(scraper.filter_qualified_buyers([b3])) == 0

    # Test 4: Target zip codes works for Fulton
    b4 = valid_buyer.copy()
    b4["target_county"] = "Cobb"
    b4["target_zip_codes"] = ["30301"]  # Fulton zip codes
    assert len(scraper.filter_qualified_buyers([b4])) == 1

    # Test 5: Asset Type (Commercial only)
    b5 = valid_buyer.copy()
    b5["property_type_preference"] = ["Land"]
    assert len(scraper.filter_qualified_buyers([b5])) == 0

    # Test 6: Missing contact info
    b6 = valid_buyer.copy()
    b6["phone"] = ""
    assert len(scraper.filter_qualified_buyers([b6])) == 0
    b6["phone"] = "4045551234"
    b6["email"] = "invalid"  # Invalid email
    assert len(scraper.filter_qualified_buyers([b6])) == 0

    # Test 7: Transaction Volume < 2
    b7 = valid_buyer.copy()
    b7["purchases_in_area_count"] = 1
    assert len(scraper.filter_qualified_buyers([b7])) == 0
