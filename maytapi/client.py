"""Synchronous Maytapi client built on ``requests``."""

import logging
from typing import Any, Dict, Iterable, List, Optional, Union

import requests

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


class Maytapi:
    """WhatsApp API client.

    Example::

        from maytapi import Maytapi

        client = Maytapi(product_id="...", token="...")
        phone_id = client.list_phones()[0]["id"]
        client.send_text(phone_id, "905301234567", "Hello from Python")

    ``product_id`` and ``token`` can also come from the ``MAYTAPI_PRODUCT_ID``
    and ``MAYTAPI_TOKEN`` environment variables. The token is never logged or
    shown in ``repr``; only a masked form is.
    """

    def __init__(
        self,
        product_id: Optional[str] = None,
        token: Optional[str] = None,
        *,
        base_url: str = DEFAULT_BASE_URL,
        timeout: float = DEFAULT_TIMEOUT,
        session: Optional[requests.Session] = None,
    ) -> None:
        product_id, token = resolve_credentials(product_id, token)
        self.product_id = product_id
        self.base_url = base_url.rstrip("/")
        self.timeout = timeout
        self._endpoints = Endpoints(product_id)
        self._owns_session = session is None
        self._session = session or requests.Session()
        self._headers = default_headers(token)
        self._masked = mask_token(token)

    def __repr__(self) -> str:
        return f"Maytapi(product_id={self.product_id!r}, token={self._masked!r})"

    # -- plumbing ---------------------------------------------------------
    def _send(self, req: Request) -> Any:
        url = self.base_url + req.path
        log.debug("%s %s (x-maytapi-key=%s)", req.method, url, self._masked)
        try:
            resp = self._session.request(
                req.method, url, json=req.json, headers=self._headers, timeout=self.timeout
            )
        except requests.RequestException as exc:
            raise MaytapiConnectionError(f"connection error: {type(exc).__name__}") from exc
        ctype = resp.headers.get("Content-Type", "")
        if req.raw and resp.status_code < 400 and "json" not in ctype:
            return resp.content
        try:
            body: Any = resp.json()
        except ValueError:
            body = resp.text
        return handle_response(resp.status_code, body)

    def close(self) -> None:
        if self._owns_session:
            self._session.close()

    def __enter__(self) -> "Maytapi":
        return self

    def __exit__(self, *exc: Any) -> None:
        self.close()

    # -- API --------------------------------------------------------------
    def list_phones(self) -> List[Dict[str, Any]]:
        """List the phones (WhatsApp instances) on this product."""
        return self._send(self._endpoints.list_phones())

    def status(self, phone_id: PhoneId) -> Dict[str, Any]:
        """Connection status of a phone."""
        return self._send(self._endpoints.status(phone_id))

    def screen(self, phone_id: PhoneId) -> bytes:
        """Screenshot of the session (PNG bytes), e.g. to show the QR code."""
        return self._send(self._endpoints.screen(phone_id))

    def queue(self, phone_id: PhoneId) -> Dict[str, Any]:
        """Messages waiting in the phone's sending queue."""
        return self._send(self._endpoints.queue(phone_id))

    def send_text(
        self, phone_id: PhoneId, to: str, text: str, *, reply_to: Optional[str] = None
    ) -> Dict[str, Any]:
        """Send a text message. ``reply_to`` is the id of a message to quote."""
        return self._send(self._endpoints.send_text(phone_id, to, text, reply_to))

    def send_media(
        self,
        phone_id: PhoneId,
        to: str,
        url_or_b64: str,
        caption: Optional[str] = None,
        filename: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Send an image, video, audio or document from a public URL or base64 data."""
        return self._send(
            self._endpoints.send_media(phone_id, to, url_or_b64, caption, filename)
        )

    def check_phones(self, phone_id: PhoneId, numbers: Iterable[str]) -> Dict[str, Any]:
        """Check which numbers are registered on WhatsApp."""
        return self._send(self._endpoints.check_phones(phone_id, numbers))

    def get_groups(self, phone_id: PhoneId) -> Dict[str, Any]:
        """List the WhatsApp groups the phone belongs to."""
        return self._send(self._endpoints.get_groups(phone_id))

    def send_group(self, phone_id: PhoneId, group_id: str, text: str) -> Dict[str, Any]:
        """Send a text message to a group (``"...@g.us"`` or the bare id)."""
        return self._send(self._endpoints.send_group(phone_id, group_id, text))

    def set_webhook(self, url: str) -> Dict[str, Any]:
        """Set the webhook URL for incoming messages and delivery receipts.

        Warning: a product has a single webhook, so this replaces the current one.
        """
        return self._send(self._endpoints.set_webhook(url))
