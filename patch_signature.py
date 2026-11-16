import re

with open("src/workflows/quality_scoring.py", "r") as f:
    content = f.read()

# Replace calculate_ts3_score
content = re.sub(
    r"def calculate_ts3_score\(\s*self,\s*buyer:\s*BuyerModel,\s*target_property_price:\s*float\s*=\s*0\.0\s*\)\s*->\s*int:",
    "def calculate_ts3_score(self, buyer: BuyerModel, target_property_price: float = 0.0, as_of_date: date | None = None) -> int:",
    content,
    flags=re.MULTILINE
)

# Replace select_top_n_per_zip
content = re.sub(
    r"def select_top_n_per_zip\(\s*self,\s*buyers:\s*List\[BuyerModel\],\s*n:\s*int\s*=\s*10\s*\)\s*->\s*Dict\[str,\s*List\[BuyerModel\]\]:",
    "def select_top_n_per_zip(self, buyers: List[BuyerModel], n: int = 10, as_of_date: date | None = None) -> Dict[str, List[BuyerModel]]:",
    content,
    flags=re.MULTILINE
)

with open("src/workflows/quality_scoring.py", "w") as f:
    f.write(content)
