#!/usr/bin/env python3
"""Ensure all required custom fields exist in GoHighLevel."""

import argparse
import logging
import sys

from src.integrations.ghl_client import GHLClient

logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(message)s")
logger = logging.getLogger(__name__)

CUSTOM_FIELDS = [
    # Contact (Buyer) Fields
    {"name": "buyer_quality_score", "dataType": "NUMERICAL"},
    {"name": "is_qualified_buyer", "dataType": "TEXT"},
    {"name": "is_hot_buyer", "dataType": "TEXT"},
    {"name": "lead_type", "dataType": "TEXT"},
    {"name": "purchases_in_area_count", "dataType": "NUMERICAL"},
    {"name": "last_purchase_date", "dataType": "DATE"},
    {"name": "avg_purchase_price", "dataType": "MONETARY"},
    {"name": "buy_box_min_price", "dataType": "MONETARY"},
    {"name": "buy_box_max_price", "dataType": "MONETARY"},
    {"name": "purchase_frequency", "dataType": "NUMERICAL"},
    {"name": "property_type_preference", "dataType": "TEXT"},
    {"name": "target_zip_codes", "dataType": "TEXT"},
    {"name": "target_counties", "dataType": "TEXT"},
    {"name": "data_source", "dataType": "TEXT"},
    {"name": "last_data_sync", "dataType": "DATE"},
    {"name": "data_quality_score", "dataType": "NUMERICAL"},
    {"name": "square_footage", "dataType": "NUMERICAL"},
    {"name": "number_of_bedrooms", "dataType": "NUMERICAL"},
    {"name": "number_of_baths", "dataType": "NUMERICAL"},
    {"name": "year_built", "dataType": "NUMERICAL"},
    {"name": "lastSalePrice", "dataType": "MONETARY"},
    {"name": "lastSaleDate", "dataType": "DATE"},
    {"name": "owneraddress", "dataType": "TEXT"},
    {"name": "ownercity", "dataType": "TEXT"},
    {"name": "ownerstate", "dataType": "TEXT"},
    {"name": "ownerzip", "dataType": "TEXT"},
    {"name": "equity", "dataType": "MONETARY"},
    {"name": "equitypct", "dataType": "NUMERICAL"},
    {"name": "valuation", "dataType": "MONETARY"},
    {"name": "arv_after_repair_value", "dataType": "MONETARY"},
    {"name": "lead_source", "dataType": "TEXT"},
    # Opportunity Fields
    {"name": "match_score", "dataType": "NUMERICAL", "model": "opportunity"},
    {"name": "match_confidence", "dataType": "TEXT", "model": "opportunity"},
    {"name": "property_address", "dataType": "TEXT", "model": "opportunity"},
    {"name": "property_city", "dataType": "TEXT", "model": "opportunity"},
    {"name": "property_state", "dataType": "TEXT", "model": "opportunity"},
    {"name": "property_zip", "dataType": "TEXT", "model": "opportunity"},
    {"name": "property_price", "dataType": "MONETARY", "model": "opportunity"},
    {"name": "property_type", "dataType": "TEXT", "model": "opportunity"},
    {"name": "property_beds", "dataType": "NUMERICAL", "model": "opportunity"},
    {"name": "property_baths", "dataType": "NUMERICAL", "model": "opportunity"},
    {"name": "property_sqft", "dataType": "NUMERICAL", "model": "opportunity"},
    {"name": "property_arv", "dataType": "MONETARY", "model": "opportunity"},
    {"name": "property_year_built", "dataType": "NUMERICAL", "model": "opportunity"},
    {"name": "match_date", "dataType": "DATE", "model": "opportunity"},
]


def main():
    parser = argparse.ArgumentParser(description="Ensure custom fields in GHL.")
    parser.add_argument(
        "--dry-run", action="store_true", help="Do not create fields, just log"
    )
    args = parser.parse_args()

    client = GHLClient()
    try:
        existing_fields = client.get_custom_fields()
    except Exception as e:
        logger.error(f"Failed to fetch existing fields: {e}")
        sys.exit(1)

    existing_names = {f.get("name"): f for f in existing_fields}
    existing_keys = {f.get("fieldKey"): f for f in existing_fields if f.get("fieldKey")}

    created_count = 0
    for field in CUSTOM_FIELDS:
        name = field["name"]
        dtype = field["dataType"]
        model = field.get("model", "contact")

        # Check by exact name or normalized key
        norm_key = (
            "contact." + client._field_key(name)
            if model == "contact"
            else "opportunity." + client._field_key(name)
        )

        if name in existing_names or norm_key in existing_keys:
            logger.info(f"Field '{name}' already exists.")
            continue

        logger.info(f"Field '{name}' is missing. Type: {dtype}, Model: {model}")
        if args.dry_run:
            logger.info(f"[DRY RUN] Would create field '{name}'")
        else:
            try:
                payload = {
                    "name": name,
                    "dataType": dtype,
                    "model": model,
                }
                res = client._request(
                    "POST",
                    f"/locations/{client.location_id}/customFields",
                    json=payload,
                )
                if res.status_code in (200, 201):
                    logger.info(f"Created field '{name}'")
                    created_count += 1
                else:
                    logger.error(f"Failed to create field '{name}': {res.text}")
            except Exception as e:
                logger.error(f"Exception creating field '{name}': {e}")

    logger.info(f"Finished. Created {created_count} fields.")


if __name__ == "__main__":
    main()
