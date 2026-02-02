"""Client for the Doffin Public API and notices endpoint."""

import logging
from typing import Optional

import httpx

from app.core.config import settings

logger = logging.getLogger(__name__)

# API paths based on Doffin documentation
SEARCH_NOTICES_PATH = "/api/v1/notices"
NOTICE_DETAIL_PATH = "/api/v1/notices/{notice_id}"
NOTICE_XML_PATH = "/api/v1/notices/{notice_id}/xml"


class DoffinClient:
    """HTTP client for interacting with the Doffin API."""

    def __init__(self):
        self.base_url = settings.doffin_api_base_url.rstrip("/")
        self.public_url = settings.doffin_public_api_url.rstrip("/")
        self.subscription_key = settings.doffin_subscription_key
        self.cpv_codes = settings.monitored_cpv_codes

    def _headers(self) -> dict:
        headers = {
            "Accept": "application/json",
            "Content-Type": "application/json",
        }
        if self.subscription_key:
            headers["Ocp-Apim-Subscription-Key"] = self.subscription_key
        return headers

    async def search_notices(
        self,
        cpv_codes: list[str] | None = None,
        published_from: str | None = None,
        published_to: str | None = None,
        page: int = 1,
        page_size: int = 50,
    ) -> dict:
        """Search for notices matching the given CPV codes.

        Tries the production API first, falls back to the public beta API.
        """
        codes = cpv_codes or self.cpv_codes

        params = {
            "page": page,
            "pageSize": page_size,
        }

        # Add CPV filter
        if codes:
            params["cpvCodes"] = ",".join(codes)

        if published_from:
            params["publishedFrom"] = published_from
        if published_to:
            params["publishedTo"] = published_to

        # Try production API first
        result = await self._try_production_api(params)
        if result is not None:
            return result

        # Fallback to public beta API
        return await self._try_public_api(params)

    async def _try_production_api(self, params: dict) -> Optional[dict]:
        """Attempt to fetch notices from the production API."""
        url = f"{self.base_url}{SEARCH_NOTICES_PATH}"
        try:
            async with httpx.AsyncClient(timeout=30.0) as client:
                resp = await client.get(
                    url, params=params, headers=self._headers()
                )
                if resp.status_code == 200:
                    return resp.json()
                logger.warning(
                    "Production API returned %d: %s", resp.status_code, resp.text[:200]
                )
        except httpx.HTTPError as exc:
            logger.warning("Production API request failed: %s", exc)
        return None

    async def _try_public_api(self, params: dict) -> dict:
        """Fetch notices from the public beta API."""
        url = f"{self.public_url}/notices"
        try:
            async with httpx.AsyncClient(timeout=30.0) as client:
                resp = await client.get(
                    url, params=params, headers={"Accept": "application/json"}
                )
                resp.raise_for_status()
                return resp.json()
        except httpx.HTTPError as exc:
            logger.error("Public API request failed: %s", exc)
            return {"notices": [], "total": 0}

    async def get_notice_detail(self, notice_id: str) -> Optional[dict]:
        """Fetch full JSON detail for a single notice."""
        url = f"{self.base_url}{NOTICE_DETAIL_PATH.format(notice_id=notice_id)}"
        try:
            async with httpx.AsyncClient(timeout=30.0) as client:
                resp = await client.get(url, headers=self._headers())
                if resp.status_code == 200:
                    return resp.json()
                logger.warning(
                    "Notice detail %s returned %d", notice_id, resp.status_code
                )
        except httpx.HTTPError as exc:
            logger.warning("Notice detail request failed for %s: %s", notice_id, exc)
        return None

    async def get_notice_xml(self, notice_id: str) -> Optional[str]:
        """Download the eForms XML for a single notice."""
        url = f"{self.base_url}{NOTICE_XML_PATH.format(notice_id=notice_id)}"
        headers = self._headers()
        headers["Accept"] = "application/xml"
        try:
            async with httpx.AsyncClient(timeout=30.0) as client:
                resp = await client.get(url, headers=headers)
                if resp.status_code == 200:
                    return resp.text
                logger.warning(
                    "Notice XML %s returned %d", notice_id, resp.status_code
                )
        except httpx.HTTPError as exc:
            logger.warning("Notice XML request failed for %s: %s", notice_id, exc)
        return None


doffin_client = DoffinClient()
