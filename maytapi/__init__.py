"""Python client for the Maytapi WhatsApp API.

    from maytapi import Maytapi
    client = Maytapi(product_id="...", token="...")
    client.send_text(phone_id, "905301234567", "Hello")

Docs and free trial: https://maytapi.com
"""

from typing import Any

from . import webhook
from ._version import __version__
from .client import Maytapi
from .errors import (
    AuthenticationError,
    MaytapiConnectionError,
    MaytapiError,
    NotFoundError,
    RateLimitError,
)

__all__ = [
    "Maytapi",
    "AsyncMaytapi",
    "webhook",
    "MaytapiError",
    "AuthenticationError",
    "NotFoundError",
    "RateLimitError",
    "MaytapiConnectionError",
    "__version__",
]


def __getattr__(name: str) -> Any:
    # Import lazily so the sync client works without httpx installed.
    if name == "AsyncMaytapi":
        from .async_client import AsyncMaytapi

        return AsyncMaytapi
    raise AttributeError(f"module 'maytapi' has no attribute {name!r}")
