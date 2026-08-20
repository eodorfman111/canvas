"""Thin async Canvas LMS API client.

All Canvas traffic originates here, server-side; the access token never reaches the browser.
Canvas allows roughly 700 requests per 10 minutes per token, so requests are paginated with
``per_page=100`` and lightly throttled.
"""

import asyncio
import re
from typing import Any

import httpx

from app.config import Settings

_LINK_RE = re.compile(r'<(?P<url>[^>]+)>;\s*rel="(?P<rel>[^"]+)"')

# ~700 req / 10 min => stay comfortably under with a small inter-request delay.
_REQUEST_DELAY_SECONDS = 0.2
_MAX_PAGES = 50


def parse_next_link(link_header: str | None) -> str | None:
    if not link_header:
        return None
    for match in _LINK_RE.finditer(link_header):
        if match.group("rel") == "next":
            return match.group("url")
    return None


class CanvasError(RuntimeError):
    pass


class CanvasClient:
    def __init__(self, settings: Settings, client: httpx.AsyncClient | None = None) -> None:
        if not settings.canvas_access_token:
            raise CanvasError("CANVAS_ACCESS_TOKEN is not configured")
        self._root = settings.canvas_api_root
        self._owns_client = client is None
        self._client = client or httpx.AsyncClient(timeout=30.0)
        self._headers = {"Authorization": f"Bearer {settings.canvas_access_token}"}

    async def __aenter__(self) -> "CanvasClient":
        return self

    async def __aexit__(self, *exc_info: object) -> None:
        await self.aclose()

    async def aclose(self) -> None:
        if self._owns_client:
            await self._client.aclose()

    async def _get(self, url: str, params: dict[str, Any] | None = None) -> httpx.Response:
        response = await self._client.get(url, params=params, headers=self._headers)
        if response.status_code == 403 and "rate limit" in response.text.lower():
            await asyncio.sleep(5)
            response = await self._client.get(url, params=params, headers=self._headers)
        if response.status_code >= 400:
            raise CanvasError(f"Canvas {response.status_code} for {url}: {response.text[:200]}")
        return response

    async def get_one(self, path: str, params: dict[str, Any] | None = None) -> dict[str, Any]:
        response = await self._get(f"{self._root}{path}", params=params)
        return response.json()

    async def get_paginated(
        self, path: str, params: dict[str, Any] | None = None
    ) -> list[dict[str, Any]]:
        query = {"per_page": 100, **(params or {})}
        url: str | None = f"{self._root}{path}"
        items: list[dict[str, Any]] = []
        pages = 0
        while url and pages < _MAX_PAGES:
            response = await self._get(url, params=query if pages == 0 else None)
            payload = response.json()
            if not isinstance(payload, list):
                raise CanvasError(f"Expected a list from {url}")
            items.extend(payload)
            url = parse_next_link(response.headers.get("link"))
            pages += 1
            if url:
                await asyncio.sleep(_REQUEST_DELAY_SECONDS)
        return items

    async def list_active_courses(self) -> list[dict[str, Any]]:
        return await self.get_paginated("/courses", {"enrollment_state": "active"})

    async def get_course(self, course_id: int) -> dict[str, Any]:
        return await self.get_one(f"/courses/{course_id}", {"include[]": "syllabus_body"})

    async def list_assignments(self, course_id: int) -> list[dict[str, Any]]:
        return await self.get_paginated(
            f"/courses/{course_id}/assignments", {"include[]": "submission"}
        )

    async def list_todo(self) -> list[dict[str, Any]]:
        return await self.get_paginated("/users/self/todo")
