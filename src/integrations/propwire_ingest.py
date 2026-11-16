import os
import csv
import logging
from pathlib import Path
from typing import List, Optional, Dict
import httpx

from src.models.schemas import PropertyModel

logger = logging.getLogger(__name__)

DEFAULT_CITY = os.environ.get("DEFAULT_CITY", "Atlanta")
DEFAULT_STATE = os.environ.get("DEFAULT_STATE", "GA")


class PropWireIngest:
    def __init__(self):
        self.api_key = os.environ.get("PROPWIRE_API_KEY")
        self.base_url = "https://api.propwire.com/v1"

    def fetch_properties(
        self, target_zips: Optional[List[str]] = None, limit: int = 100
    ) -> List[PropertyModel]:
        """Fetch properties from PropWire API with fallback to CSV."""
        if not self.api_key:
            logger.warning("PROPWIRE_API_KEY not set, falling back to CSV.")
            return self.parse_csv_fallback()

        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "User-Agent": (
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                "AppleWebKit/537.36 (KHTML, like Gecko) "
                "Chrome/91.0.4472.124 Safari/537.36"
            ),
        }

        params = {"limit": limit}
        if target_zips:
            params["zips"] = ",".join(target_zips)

        try:
            with httpx.Client(timeout=10.0) as client:
                response = client.get(
                    f"{self.base_url}/properties", headers=headers, params=params
                )
                response.raise_for_status()
                data = response.json()

                properties = []
                for item in data.get("data", []):
                    city = item.get("city")
                    state = item.get("state")
                    properties.append(
                        PropertyModel(
                            property_id=str(item.get("id", "")),
                            address=item.get("address", ""),
                            city=city if city else DEFAULT_CITY,
                            state=state if state else DEFAULT_STATE,
                            zip_code=item.get("zip", ""),
                            county=item.get("county", "Fulton"),
                            price=float(item.get("price", 0.0)),
                            estimated_arv=float(item.get("arv", 0.0)),
                            property_type=item.get("type", "SFR"),
                            beds=int(item.get("beds", 0)) if item.get("beds") else None,
                            baths=(
                                float(item.get("baths", 0))
                                if item.get("baths")
                                else None
                            ),
                            sqft=int(item.get("sqft", 0)) if item.get("sqft") else None,
                            data_source="PropWire",
                        )
                    )
                return properties

        except (httpx.HTTPStatusError, httpx.RequestError, httpx.ConnectTimeout) as e:
            logger.warning("PropWire API error: %s. Falling back to CSV.", str(e))
            return self.parse_csv_fallback()

    def parse_csv_fallback(
        self, fallback_dir: Optional[Path] = None
    ) -> List[PropertyModel]:
        """Parse CSV fallback when API fails, with duplicate merging."""
        if fallback_dir is None:
            fallback_dir = Path("data/propwire_fallback")

        if not fallback_dir.exists():
            fallback_dir.mkdir(parents=True, exist_ok=True)
            return []

        csv_files = list(fallback_dir.glob("*.csv"))
        if not csv_files:
            return []

        # Get newest csv
        newest_csv = max(csv_files, key=lambda p: p.stat().st_mtime)

        properties_map: Dict[str, PropertyModel] = {}
        with open(newest_csv, mode="r", encoding="utf-8") as f:
            reader = csv.DictReader(f)
            for row in reader:
                try:
                    price_val = (
                        float(row.get("price", 0.0)) if row.get("price") else 0.0
                    )
                    arv_val = float(row.get("arv", 0.0)) if row.get("arv") else 0.0
                    
                    address = row.get("address", "")
                    zip_code = row.get("zip", "")
                    city = row.get("city")
                    state = row.get("state")
                    
                    prop = PropertyModel(
                        address=address,
                        city=city if city else DEFAULT_CITY,
                        state=state if state else DEFAULT_STATE,
                        zip_code=zip_code,
                        county=row.get("county", "Fulton"),
                        price=price_val,
                        estimated_arv=arv_val,
                        property_type=row.get("type", "SFR"),
                        data_source="PropWire",
                    )
                    
                    # Deduplication key based on zip and uppercase address
                    dedup_key = f"{zip_code}_{address.upper().strip()}"
                    properties_map[dedup_key] = prop
                    
                except Exception as e:
                    logger.debug("Skipping invalid row %s: %s", row, e)

        return list(properties_map.values())
