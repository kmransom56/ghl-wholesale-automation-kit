import re

with open("src/integrations/dealdriven_scraper.py", "r") as f:
    content = f.read()

# Add ValidationError import if missing
if "ValidationError" not in content:
    content = content.replace("from src.models.schemas import BuyerModel, PropertyModel", "from src.models.schemas import BuyerModel, PropertyModel\nfrom pydantic import ValidationError")

# Fix the exception handler
content = content.replace("except Exception:", "except (ValueError, ValidationError, KeyError, TypeError):")

# Fix the county filtering logic
county_logic_old = """                if county != "fulton" and not zips:

                    is_fulton = "fulton" in county
                    if not is_fulton and not zips:
                        continue"""

county_logic_new = """                if "fulton" not in county and not zips:
                    continue"""

content = content.replace(county_logic_old, county_logic_new)

with open("src/integrations/dealdriven_scraper.py", "w") as f:
    f.write(content)

