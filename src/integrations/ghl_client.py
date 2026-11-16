"""GoHighLevel API client (Lead Connector / services.leadconnectorhq.com)."""

from __future__ import annotations

import logging
import os
import re
import time
import threading
from typing import Any, List, Union

import requests
from dotenv import load_dotenv

load_dotenv()
logger = logging.getLogger(__name__)


class TokenBucketRateLimiter:
    """Token bucket rate limiter to ensure we do not exceed a given rate."""

    def __init__(self, rate: float, capacity: float):
        self.rate = rate
        self.capacity = capacity
        self.tokens = capacity
        self.last_update = time.monotonic()
        self.lock = threading.Lock()

    def wait(self):
        while True:
            with self.lock:
                now = time.monotonic()
                elapsed = now - self.last_update
                self.tokens = min(self.capacity, self.tokens + elapsed * self.rate)
                self.last_update = now

                if self.tokens >= 1.0:
                    self.tokens -= 1.0
                    return

                sleep_time = (1.0 - self.tokens) / self.rate
            time.sleep(sleep_time)


class GHLClient:
    """Sync GHL client for contacts, custom fields, opportunities, and workflows."""

    def __init__(
        self,
        api_key: str | None = None,
        location_id: str | None = None,
        base_url: str | None = None,
    ) -> None:
        self.api_key = api_key or os.getenv("GHL_API_KEY", "")
        self.location_id = location_id or os.getenv("GHL_LOCATION_ID", "")
        self.base_url = (
            base_url
            or os.getenv("GHL_BASE_URL", "https://services.leadconnectorhq.com")
        ).rstrip("/")
        self.session = requests.Session()
        self.session.headers.update(
            {
                "Authorization": f"Bearer {self.api_key}",
                "Content-Type": "application/json",
                "Version": "2021-07-28",
                "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
            }
        )
        self.rate_limiter = TokenBucketRateLimiter(rate=8.0, capacity=8.0)
        self._custom_field_cache = None

    def _request(self, method: str, path: str, **kwargs: Any) -> requests.Response:
        self.rate_limiter.wait()
        url = f"{self.base_url}{path}"
        response = self.session.request(method, url, timeout=30, **kwargs)
        return response

    @staticmethod
    def _field_key(name: str) -> str:
        key = re.sub(r"[^a-zA-Z0-9]+", "_", name.strip().lower())
        return key.strip("_")

    def create_custom_field(
        self,
        field_name: str,
        field_type: str,
        description: str = "",
        options: list[str] | None = None,
    ) -> dict[str, Any]:
        payload: dict[str, Any] = {
            "name": field_name,
            "dataType": field_type,
            "description": description,
        }
        if field_type == "SINGLE_OPTIONS" and options:
            payload["picklistOptions"] = options
        response = self._request(
            "POST",
            f"/locations/{self.location_id}/customFields",
            json=payload,
        )
        if response.status_code not in (200, 201):
            raise RuntimeError(
                f"create_custom_field failed ({response.status_code}): {response.text}"
            )
        return response.json()

    def get_custom_fields(self) -> list[dict[str, Any]]:
        response = self._request("GET", f"/locations/{self.location_id}/customFields")
        if response.status_code != 200:
            raise RuntimeError(
                f"get_custom_fields failed ({response.status_code}): {response.text}"
            )
        data = response.json()
        return data.get("customFields", data.get("fields", []))

    def get_custom_fields_cached(self) -> list[dict[str, Any]]:
        if self._custom_field_cache is None:
            self._custom_field_cache = self.get_custom_fields()
        return self._custom_field_cache

    def create_contact(
        self,
        name: str = "",
        email: str = "",
        phone: str = "",
        **custom_fields: Any,
    ) -> dict[str, Any]:
        parts = name.split(maxsplit=1)
        payload: dict[str, Any] = {
            "locationId": self.location_id,
            "firstName": parts[0] if parts else "",
            "lastName": parts[1] if len(parts) > 1 else "",
            "email": email,
            "phone": phone,
        }
        if custom_fields:
            payload["customFields"] = [
                {"key": self._field_key(k), "field_value": str(v)}
                for k, v in custom_fields.items()
            ]
        response = self._request("POST", "/contacts/", json=payload)
        if response.status_code not in (200, 201):
            raise RuntimeError(
                f"create_contact failed ({response.status_code}): {response.text}"
            )
        body = response.json()
        contact = body.get("contact", body)
        return {"id": contact.get("id"), "name": name, "raw": contact}

    def get_contact(self, contact_id: str) -> dict[str, Any]:
        response = self._request("GET", f"/contacts/{contact_id}")
        if response.status_code != 200:
            raise RuntimeError(
                f"get_contact failed ({response.status_code}): {response.text}"
            )
        body = response.json()
        return body.get("contact", body)

    def update_contact_field(
        self, contact_id: str, field_name: str, value: Any
    ) -> dict[str, Any]:
        payload = {
            "customFields": [
                {"key": self._field_key(field_name), "field_value": str(value)}
            ]
        }
        response = self._request("PUT", f"/contacts/{contact_id}", json=payload)
        if response.status_code not in (200, 204):
            raise RuntimeError(
                f"update_contact_field failed ({response.status_code}): {response.text}"
            )
        return {"success": True, "contact_id": contact_id}

    def update_multiple_fields(
        self, contact_id: str, fields: dict[str, Any]
    ) -> dict[str, Any]:
        payload = {
            "customFields": [
                {"key": self._field_key(k), "field_value": str(v)}
                for k, v in fields.items()
            ]
        }
        response = self._request("PUT", f"/contacts/{contact_id}", json=payload)
        if response.status_code not in (200, 204):
            raise RuntimeError(
                f"update_multiple_fields failed ({response.status_code}): {response.text}"
            )
        return {
            "success": True,
            "contact_id": contact_id,
            "fields_updated": len(fields),
        }

    def create_opportunity(
        self,
        contact_id: str,
        title: str,
        stage_id: str,
        pipeline_id: str,
        monetary_value: float,
        custom_fields: Union[List[dict], dict],
        status: str = "open",
    ) -> dict[str, Any]:
        formatted_fields = []
        if isinstance(custom_fields, dict):
            cf_list = self.get_custom_fields_cached()
            key_to_id = {}
            for field in cf_list:
                field_id = field.get("id")
                if not field_id:
                    continue
                if field.get("fieldKey"):
                    key_to_id[field["fieldKey"]] = field_id
                if field.get("name"):
                    key_to_id[field["name"]] = field_id
                # Normalized mapping
                if field.get("name"):
                    key_to_id[self._field_key(field["name"])] = field_id

            for k, v in custom_fields.items():
                field_id = key_to_id.get(k) or key_to_id.get(self._field_key(k)) or k
                formatted_fields.append({"id": field_id, "field_value": v})
        elif isinstance(custom_fields, list):
            formatted_fields = custom_fields

        payload: dict[str, Any] = {
            "locationId": self.location_id,
            "contactId": contact_id,
            "name": title,
            "monetaryValue": monetary_value,
            "status": status,
            "pipelineId": pipeline_id,
            "pipelineStageId": stage_id,
        }
        if formatted_fields:
            payload["customFields"] = formatted_fields

        response = self._request("POST", "/opportunities/", json=payload)
        if response.status_code not in (200, 201):
            raise RuntimeError(
                f"create_opportunity failed ({response.status_code}): {response.text}"
            )
        body = response.json()
        opp = body.get("opportunity", body)
        return {"success": True, "opportunity_id": opp.get("id")}

    def execute_workflow(self, workflow_id: str, contact_id: str) -> dict[str, Any]:
        payload = {"contactId": contact_id}
        response = self._request(
            "POST", f"/workflows/{workflow_id}/trigger", json=payload
        )
        if response.status_code not in (200, 201):
            raise RuntimeError(
                f"execute_workflow failed ({response.status_code}): {response.text}"
            )
        return {"success": True}

    def test_connection(self) -> bool:
        try:
            self.get_custom_fields()
            return True
        except Exception as exc:
            logger.error("GHL connection test failed: %s", exc)
            return False
