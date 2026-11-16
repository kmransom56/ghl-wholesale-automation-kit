import re

with open("tests/test_quality_scoring.py", "r") as f:
    content = f.read()

# Replace test_calculate_ts3_score to test boundary condition and as_of_date
new_test = """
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
            purchase_frequency=12
        )
        score = scorer.calculate_ts3_score(buyer, target_property_price=105000, as_of_date=fixed_date)
        assert score == 30 + 25 + 25 + 15 + 5 # 100
        
        # Mid score with 31 days (should be 20 pts)
        buyer2 = BuyerModel(
            name="John Doe",
            email="test@test.com",
            phone="+14048675309",
            last_purchase_date=fixed_date - timedelta(days=31), # 20
            purchases_in_area_count=3, # 15
            avg_purchase_price=100000,
            purchase_frequency=5 # 10
        )
        score2 = scorer.calculate_ts3_score(buyer2, target_property_price=115000, as_of_date=fixed_date)
        assert score2 == 20 + 15 + 15 + 10 + 2 # 62
        
        # Low score
        buyer3 = BuyerModel(
            name="Unknown",
            email="test@test.com",
            phone="+14048675309",
            last_purchase_date=fixed_date - timedelta(days=200), # 0
            purchases_in_area_count=0, # 0
            avg_purchase_price=100000,
            purchase_frequency=0 # 0
        )
        score3 = scorer.calculate_ts3_score(buyer3, target_property_price=150000, as_of_date=fixed_date)
        assert score3 == 0
"""

content = re.sub(
    r"    def test_calculate_ts3_score\(self, scorer: InvestorScorer\) -> None:.*?def test_select_top_n_per_zip",
    new_test.strip("\n") + "\n\n    def test_select_top_n_per_zip",
    content,
    flags=re.DOTALL
)

with open("tests/test_quality_scoring.py", "w") as f:
    f.write(content)
