"""DealDriven investor scraper (Playwright — no API key required)."""

from __future__ import annotations

import logging
import re
from typing import Any

from datetime import date, datetime
from src.models.schemas import BuyerModel, PropertyModel
from pydantic import ValidationError
def _normalize_address_record(full_address: str) -> dict[str, str]:
    """Local address normalizer (scourgify.normalize does not exist in scourgify >=1.0)."""
    import re

    full_address = full_address.strip()
    address_line_1 = full_address
    postal_code = ""

    zip_pattern = re.compile(r"\b(\d{5})(?:[-\s]*(\d{4}))?\b")
    for part in full_address.split(","):
        m = zip_pattern.search(part.strip())
        if m:
            postal_code = m.group(1)
            address_line_1 = zip_pattern.sub("", full_address).strip()
            address_line_1 = re.sub(r"\s*[,;\s]+\s*$", "", address_line_1).strip()
            break

    return {"address_line_1": address_line_1, "postal_code": postal_code}


normalize_address_record = _normalize_address_record


from playwright.async_api import Page, async_playwright

logger = logging.getLogger(__name__)


class DealDrivenScraper:
    def __init__(
        self,
        base_url: str = "https://app.dealdriven.com",
        timeout_ms: int = 30_000,
    ):
        self.base_url = base_url.rstrip("/")
        self.timeout = timeout_ms

    async def get_investors(self, username: str, password: str) -> list[dict[str, Any]]:
        async with async_playwright() as playwright:
            browser = await playwright.chromium.launch(headless=True)
            context = await browser.new_context()
            page = await context.new_page()
            try:
                await self._login(page, username, password)
                await page.goto(f"{self.base_url}/investors", wait_until="networkidle")
                investors = await self._scrape_investors_list(page)
                logger.info("Scraped %s investors from DealDriven", len(investors))
                return investors
            finally:
                await context.close()
                await browser.close()

    async def _login(self, page: Page, username: str, password: str) -> None:
        await page.goto(f"{self.base_url}/login", wait_until="networkidle")
        await page.fill('input[name="email"], input[type="email"]', username)
        await page.fill('input[name="password"], input[type="password"]', password)
        await page.click('button:has-text("Sign In"), button[type="submit"]')
        await page.wait_for_load_state("networkidle", timeout=self.timeout)

    async def _scrape_investors_list(self, page: Page) -> list[dict[str, Any]]:
        investors: list[dict[str, Any]] = []
        if not await page.query_selector("table tbody tr"):
            logger.warning(
                "DealDriven investors table not found " "— selectors may have changed"
            )
            return investors

        rows = await page.query_selector_all("table tbody tr")
        for row in rows:
            cells = await row.query_selector_all("td")
            if len(cells) < 3:
                continue
            name = (await cells[0].text_content() or "").strip()
            email = (
                (await cells[1].text_content() or "").strip() if len(cells) > 1 else ""
            )
            phone = (
                (await cells[2].text_content() or "").strip() if len(cells) > 2 else ""
            )
            cash_text = (
                (await cells[3].text_content() or "").strip() if len(cells) > 3 else ""
            )
            deals_text = (
                (await cells[4].text_content() or "").strip() if len(cells) > 4 else ""
            )
            if not name:
                continue
            investors.append(
                {
                    "name": name,
                    "email": email,
                    "phone": phone,
                    "cash_available": self._parse_currency(cash_text),
                    "deals_per_year": self._parse_number(deals_text),
                    "min_property_price": 0,
                    "max_property_price": 9_999_999_999,
                    "preferred_property_types": [],
                    "target_markets": [],
                    "status": "active",
                }
            )
        return investors

    @staticmethod
    def _parse_currency(value: str) -> float:
        cleaned = value.replace("$", "").replace(",", "").strip()
        try:
            return float(cleaned)
        except ValueError:
            return 0.0

    @staticmethod
    def _parse_number(value: str) -> int:
        match = re.search(r"\d+", value or "")
        return int(match.group()) if match else 0

    def fetch_raw_buyers(self, limit: int = 1000) -> list[dict[str, Any]]:
        return []

    def filter_qualified_buyers(
        self, raw_buyers: list[dict[str, Any]]
    ) -> list[BuyerModel]:
        qualified = []
        today = date.today()
        for raw in raw_buyers:
            try:
                # 1. Active Cash Buyer
                last_purchase = raw.get("last_purchase_date")
                if not last_purchase:
                    continue
                if isinstance(last_purchase, str):
                    last_purchase = datetime.fromisoformat(last_purchase).date()
                if (today - last_purchase).days >= 365:
                    continue

                # 2. Fulton County Target
                county = raw.get("target_county", "").lower()
                zips = raw.get("target_zip_codes", [])
                if "fulton" not in county and not zips:
                    continue

                # 3. Asset Type
                prefs = raw.get("property_type_preference", [])
                if "SFR" not in prefs and "MFR" not in prefs:
                    continue

                # 4. Contact Completeness
                phone = raw.get("phone", "")
                email = raw.get("email", "")
                if not phone or not email:
                    continue

                # 5. Transaction Volume
                transactions = raw.get("purchases_in_area_count", 0)
                if transactions < 2:
                    continue

                # Try to instantiate BuyerModel
                buyer = BuyerModel(**raw)
                buyer.is_qualified = True
                qualified.append(buyer)
            except (ValueError, ValidationError, KeyError, TypeError):
                continue
        return qualified

    def deduplicate_properties(
        self, properties: list[PropertyModel]
    ) -> list[PropertyModel]:
        seen = {}
        for prop in properties:
            full_address = f"{prop.address}, {prop.city}, {prop.state} {prop.zip_code}"
            try:
                normalized = normalize_address_record(full_address)
                line1 = normalized.get("address_line_1", "").upper()
                zip5 = normalized.get("postal_code", "")[:5]
                key = f"{zip5}_{line1}"
            except Exception:
                # Fallback
                cleaned = full_address.upper().replace(" ", "")
                key = cleaned

            if key in seen:
                existing = seen[key]
                if prop.price > existing.price:  # newest listing price
                    seen[key] = prop
            else:
                seen[key] = prop
        return list(seen.values())
