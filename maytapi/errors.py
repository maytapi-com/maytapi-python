"""Exceptions raised by the Maytapi client."""

from typing import Any, Optional


class MaytapiError(Exception):
    """Base error for every failure coming from the Maytapi API or the transport.

    Attributes:
        status: HTTP status code, or ``None`` for network/validation errors.
        message: Human readable error message (from the API when available).
        status_code: Alias of ``status``.
        response: Parsed JSON body (or raw text) returned by the API, if any.
        code: Maytapi error code such as ``"W05"``, or ``None``.
    """

    def __init__(
        self,
        message: str,
        status_code: Optional[int] = None,
        response: Any = None,
        code: Optional[str] = None,
    ) -> None:
        super().__init__(message)
        self.message = message
        self.status_code = status_code
        self.response = response
        self.code = code

    @property
    def status(self) -> Optional[int]:
        return self.status_code

    def __str__(self) -> str:
        if self.status_code is not None:
            return f"[{self.status_code}] {self.message}"
        return self.message

    def __repr__(self) -> str:
        return (
            f"{type(self).__name__}(status={self.status_code!r}, "
            f"message={self.message!r}, code={self.code!r})"
        )


class AuthenticationError(MaytapiError):
    """Invalid product id or API token (HTTP 401 / 403)."""


class NotFoundError(MaytapiError):
    """Unknown product, phone or resource (HTTP 404)."""


class RateLimitError(MaytapiError):
    """Too many requests (HTTP 429)."""


class MaytapiConnectionError(MaytapiError):
    """Network problem or timeout before a response was received."""
