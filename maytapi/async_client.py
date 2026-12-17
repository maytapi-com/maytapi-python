"""Asynchronous Maytapi client built on ``httpx``.

Install with ``pip install "maytapi[async]"``.
"""

import logging
from typing import Any, Dict, Iterable, List, Optional, Union

try:
    import httpx
except ImportError as exc:  # pragma: no cover - exercised only without httpx
    raise ImportError(
        'AsyncMaytapi needs httpx. Install it with: pip install "maytapi[async]"'
    ) from exc

from ._core import (
    DEFAULT_BASE_URL,
    DEFAULT_TIMEOUT,
    Endpoints,
    Request,
    default_headers,
    handle_response,
    mask_token,
    resolve_credentials,
)
from .errors import MaytapiConnectionError

log = logging.getLogger("maytapi")

PhoneId = Union[str, int]


class AsyncMaytapi:
    """Async WhatsApp API client with the same methods as :class:`Maytapi`.

    Example::

        import asyncio
        from maytapi import AsyncMaytapi

        async def main():
            async with AsyncMaytapi() as client:   # MAYTAPI_* env vars
                await client.send_text("12345", "905301234567", "Hello")

        asyncio.run(main())
    """

    def __init__(
        self,
        product_id: Optional[str] = None,
        token: Optional[str] = None,
        *,
        base_url: str = DEFAULT_BASE_URL,
        timeout: float = DEFAULT_TIMEOUT,
        client: Optional["httpx.AsyncClient"] = None,
    ) -> None:
        product_id, token = resolve_credentials(product_id, token)
        self.product_id = product_id
        self.base_url = base_url.rstrip("/")
        self.timeout = timeout
        self._endpoints = Endpoints(product_id)
        self._owns_client = client is None
        self._client = client or httpx.AsyncClient()
        self._headers = default_headers(token)
        self._masked = mask_token(token)

    def __repr__(self) -> str:
        return f"AsyncMaytapi(product_id={self.product_id!r}, token={self._masked!r})"

    # -- plumbing ---------------------------------------------------------
    async def _send(self, req: Request) -> Any:
        url = self.base_url + req.path
        log.debug("%s %s (x-maytapi-key=%s)", req.method, url, self._masked)
        try:
            resp = await self._client.request(
                req.method, url, json=req.json, headers=self._headers, timeout=self.timeout
            )
        except httpx.HTTPError as exc:
            raise MaytapiConnectionError(f"connection error: {type(exc).__name__}") from exc
        ctype = resp.headers.get("Content-Type", "")
        if req.raw and resp.status_code < 400 and "json" not in ctype:
            return resp.content
        try:
            body: Any = resp.json()
        except ValueError:
            body = resp.text
        return handle_response(resp.status_code, body)

    async def aclose(self) -> None:
        if self._owns_client:
            await self._client.aclose()

    async def __aenter__(self) -> "AsyncMaytapi":
        return self

    async def __aexit__(self, *exc: Any) -> None:
        await self.aclose()

    # -- API --------------------------------------------------------------
    async def list_phones(self) -> List[Dict[str, Any]]:
        return await self._send(self._endpoints.list_phones())

    async def status(self, phone_id: PhoneId) -> Dict[str, Any]:
        return await self._send(self._endpoints.status(phone_id))

    async def screen(self, phone_id: PhoneId) -> bytes:
        return await self._send(self._endpoints.screen(phone_id))

    async def queue(self, phone_id: PhoneId) -> Dict[str, Any]:
        return await self._send(self._endpoints.queue(phone_id))

    async def send_text(
        self, phone_id: PhoneId, to: str, text: str, *, reply_to: Optional[str] = None
    ) -> Dict[str, Any]:
        return await self._send(self._endpoints.send_text(phone_id, to, text, reply_to))

    async def send_media(
        self,
        phone_id: PhoneId,
        to: str,
        url_or_b64: str,
        caption: Optional[str] = None,
        filename: Optional[str] = None,
    ) -> Dict[str, Any]:
        return await self._send(
            self._endpoints.send_media(phone_id, to, url_or_b64, caption, filename)
        )

    async def check_phones(self, phone_id: PhoneId, numbers: Iterable[str]) -> Dict[str, Any]:
        return await self._send(self._endpoints.check_phones(phone_id, numbers))

    async def get_groups(self, phone_id: PhoneId) -> Dict[str, Any]:
        return await self._send(self._endpoints.get_groups(phone_id))

    async def send_group(self, phone_id: PhoneId, group_id: str, text: str) -> Dict[str, Any]:
        return await self._send(self._endpoints.send_group(phone_id, group_id, text))

    async def set_webhook(self, url: str) -> Dict[str, Any]:
        """Replaces the product's single webhook URL."""
        return await self._send(self._endpoints.set_webhook(url))
