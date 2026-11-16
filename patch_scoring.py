import re

with open("src/workflows/quality_scoring.py", "r") as f:
    content = f.read()

# Replace calculate_ts3_score signature
content = content.replace(
    "def calculate_ts3_score(self, buyer: BuyerModel, target_property_price: float = 0.0) -> int:",
    "def calculate_ts3_score(self, buyer: BuyerModel, target_property_price: float = 0.0, as_of_date: date | None = None) -> int:"
)

# Replace date.today() usage
content = content.replace(
    "days_since = (date.today() - buyer.last_purchase_date).days",
    "days_since = ((as_of_date or date.today()) - buyer.last_purchase_date).days"
)

# Fix < 30 to <= 30
content = content.replace(
    "if days_since < 30:",
    "if days_since <= 30:"
)

# Replace select_top_n_per_zip signature
content = content.replace(
    "def select_top_n_per_zip(self, buyers: List[BuyerModel], n: int = 10) -> Dict[str, List[BuyerModel]]:",
    "def select_top_n_per_zip(self, buyers: List[BuyerModel], n: int = 10, as_of_date: date | None = None) -> Dict[str, List[BuyerModel]]:"
)

with open("src/workflows/quality_scoring.py", "w") as f:
    f.write(content)
