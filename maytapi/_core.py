"""Transport independent request building and response handling.

Both the sync (``requests``) and the async (``httpx``) clients use the
functions here, so the two clients always send identical requests and
raise identical errors.
"""

import os
import re
from typing import Any, Dict, Iterable, List, NamedTuple, Optional, Tuple

from ._version import __version__
from .errors import (
    AuthenticationError,
    MaytapiError,
    NotFoundError,
    RateLimitError,
)

DEFAULT_BASE_URL = "https://api.maytapi.com/api"
DEFAULT_TIMEOUT = 30.0
USER_AGENT = f"maytapi-python/{__version__}"

_NON_DIGITS = re.compile(r"[^\d]")


class Request(NamedTuple):
    method: str
    path: str
    json: Optional[Dict[str, Any]] = None
    raw: bool = False  # True: return bytes (e.g. /screen PNG) instead of JSON


def resolve_credentials(product_id: Optional[str], token: Optional[str]) -> Tuple[str, str]:
    product_id = product_id or os.environ.get("MAYTAPI_PRODUCT_ID")
    token = token or os.environ.get("MAYTAPI_TOKEN")
    if not product_id:
        raise MaytapiError("product_id is required (argument or MAYTAPI_PRODUCT_ID env var)")
    if not token:
        raise MaytapiError("token is required (argument or MAYTAPI_TOKEN env var)")
    return str(product_id), str(token)


def mask_token(token: str) -> str:
    """``"b267697c-1111-2222-3333-2435e812efc1"`` -> ``"b267****efc1"``."""
    if len(token) <= 8:
        return "****"
    return f"{token[:4]}****{token[-4:]}"


def default_headers(token: str) -> Dict[str, str]:
    return {
        "x-maytapi-key": token,
        "Content-Type": "application/json",
        "Accept": "application/json",
        "User-Agent": USER_AGENT,
    }


def normalize_number(to: str) -> str:
    """Normalize a recipient.

    Maytapi expects the number with country code and no special characters:
    ``"+90 (530) 123-45-67"`` becomes ``"905301234567"``. WhatsApp ids that
    already carry a suffix (``...@c.us`` for people, ``...@g.us`` for groups)
    are returned unchanged.
    """
    to = str(to).strip()
    if "@" in to:
        return to
    digits = _NON_DIGITS.sub("", to)
    if not digits:
        raise MaytapiError(f"invalid phone number: {to!r}")
    return digits


def normalize_group(group_id: str) -> str:
    group_id = str(group_id).strip()
    if not group_id:
        raise MaytapiError("group_id is required")
    return group_id if "@" in group_id else f"{group_id}@g.us"


def _phone(phone_id: Any) -> str:
    if phone_id is None or str(phone_id).strip() == "":
        raise MaytapiError("phone_id is required. Use list_phones() to find it.")
    return str(phone_id).strip()


class Endpoints:
    """Builds :class:`Request` objects for every supported API call."""

    def __init__(self, product_id: str) -> None:
        self.product_id = product_id

    def _p(self, *parts: str) -> str:
        return "/" + "/".join([self.product_id, *parts])

    # -- phones -----------------------------------------------------------
    def list_phones(self) -> Request:
        return Request("GET", self._p("listPhones"))

    def status(self, phone_id: Any) -> Request:
        return Request("GET", self._p(_phone(phone_id), "status"))

    def screen(self, phone_id: Any) -> Request:
        return Request("GET", self._p(_phone(phone_id), "screen"), raw=True)

    def queue(self, phone_id: Any) -> Request:
        return Request("GET", self._p(_phone(phone_id), "queue"))

    # -- messages ---------------------------------------------------------
    def send_text(
        self, phone_id: Any, to: str, text: str, reply_to: Optional[str] = None
    ) -> Request:
        if not text:
            raise MaytapiError("text is required")
        body: Dict[str, Any] = {
            "to_number": normalize_number(to),
            "type": "text",
            "message": text,
        }
        if reply_to:
            body["reply_to"] = reply_to
        return Request("POST", self._p(_phone(phone_id), "sendMessage"), body)

    def send_media(
        self,
        phone_id: Any,
        to: str,
        url_or_b64: str,
        caption: Optional[str] = None,
        filename: Optional[str] = None,
    ) -> Request:
        if not url_or_b64:
            raise MaytapiError("url_or_b64 (public URL or base64 data) is required")
        body: Dict[str, Any] = {
            "to_number": normalize_number(to),
            "type": "media",
            "message": url_or_b64,
        }
        if caption:
            body["text"] = caption
        if filename:
            body["filename"] = filename
        return Request("POST", self._p(_phone(phone_id), "sendMessage"), body)

    def send_group(self, phone_id: Any, group_id: str, text: str) -> Request:
        if not text:
            raise MaytapiError("text is required")
        body = {"to_number": normalize_group(group_id), "type": "text", "message": text}
        return Request("POST", self._p(_phone(phone_id), "sendMessage"), body)

    # -- contacts / groups -----------------------------------------------
    def check_phones(self, phone_id: Any, numbers: Iterable[str]) -> Request:
        if isinstance(numbers, str):
            numbers = [numbers]
        nums: List[str] = [normalize_number(n) for n in numbers]
        if not nums:
            raise MaytapiError("numbers must not be empty")
        return Request("POST", self._p(_phone(phone_id), "checkPhones"), {"numbers": nums})

    def get_groups(self, phone_id: Any) -> Request:
        return Request("GET", self._p(_phone(phone_id), "getGroups"))

    # -- webhook ----------------------------------------------------------
    def set_webhook(self, url: str) -> Request:
        if not url or not str(url).startswith(("http://", "https://")):
            raise MaytapiError("webhook url must start with http:// or https://")
        return Request("POST", self._p("setWebhook"), {"webhook": url})


_STATUS_ERRORS = {
    401: AuthenticationError,
    403: AuthenticationError,
    404: NotFoundError,
    429: RateLimitError,
}


def _error_details(body: Any) -> Tuple[Optional[str], Optional[str]]:
    """Find the error message and code in a Maytapi error body.

    Seen formats::

        {"success": false, "message": "..."}
        {"success": false, "error": {"message": "...", "code": "..."}}
        {"success": false, "data": {"type": "error", "message": "Lib not loaded", "code": "W05"}}
    """
    if not isinstance(body, dict):
        return None, None
    message: Any = None
    code: Any = body.get("code")
    for key in ("message", "error", "data"):
        value = body.get(key)
        if isinstance(value, dict):
            if code is None:
                code = value.get("code")
            value = value.get("message")
        if isinstance(value, str) and value:
            message = value
            break
    if message is None and isinstance(body.get("error"), dict):
        message = str(body["error"])
    return message, (str(code) if code not in (None, "") else None)


def handle_response(status_code: int, body: Any) -> Any:
    """Return the parsed body or raise :class:`MaytapiError`.

    ``body`` is the parsed JSON, the raw text, or bytes for binary endpoints.
    Maytapi reports most failures as ``{"success": false, ...}`` (sometimes
    with HTTP 200), so both the status and the flag are checked. The message
    is read from ``message``, ``error`` or ``data.message``; a Maytapi error
    code (e.g. ``W05``) is appended to the text and kept on ``error.code``.
    """
    message, code = _error_details(body)

    if status_code >= 400:
        cls = _STATUS_ERRORS.get(status_code, MaytapiError)
        if not message and isinstance(body, str) and body:
            message = body[:500]
        text = message or f"HTTP {status_code}"
    elif isinstance(body, dict) and body.get("success") is False:
        cls = MaytapiError
        text = message or "request failed"
    else:
        return body

    if code:
        text = f"{text} ({code})"
    raise cls(text, status_code, body, code=code)
