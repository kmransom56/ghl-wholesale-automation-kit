from src.integrations.dealdriven_scraper import DealDrivenScraper
from src.models.schemas import PropertyModel


def test_deduplicate_properties():
    scraper = DealDrivenScraper()

    p1 = PropertyModel(
        address="123 Main St",
        city="Atlanta",
        state="GA",
        zip_code="30303",
        price=100000,
    )

    p2 = PropertyModel(
        address="123 main st",
        city="Atlanta",
        state="GA",
        zip_code="30303-1234",
        price=110000,
    )

    p3 = PropertyModel(
        address="456 Elm St",
        city="Atlanta",
        state="GA",
        zip_code="30301",
        price=150000,
    )

    # Malformed address
    p4 = PropertyModel(
        address="Invalid Addr !!!",
        city="Unknown",
        state="GA",
        zip_code="00000",
        price=50000,
    )
    p5 = PropertyModel(
        address="invalid addr !!!",
        city="Unknown",
        state="GA",
        zip_code="00000",
        price=60000,
    )

    properties = [p1, p2, p3, p4, p5]
    deduped = scraper.deduplicate_properties(properties)

    assert len(deduped) == 3

    # 123 Main St should be kept with newest price (110000)
    # 456 Elm St is unique
    # Malformed address should fallback and deduplicate, keeping 60000

    prices = [p.price for p in deduped]
    assert 110000 in prices
    assert 100000 not in prices
    assert 150000 in prices
    assert 60000 in prices
    assert 50000 not in prices
