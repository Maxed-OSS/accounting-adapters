"""Exception hierarchy for accounting-adapters."""

from __future__ import annotations

from typing import Optional


class AdapterError(Exception):
    """Base class for all adapter errors."""


class AuthError(AdapterError):
    """Raised when credentials are missing, invalid, or expired (HTTP 401/403)."""


class RateLimitError(AdapterError):
    """Raised when the upstream API reports rate limiting (HTTP 429).

    ``retry_after`` carries the server-suggested wait in seconds, when known.
    """

    def __init__(self, message: str, retry_after: Optional[float] = None) -> None:
        super().__init__(message)
        self.retry_after = retry_after


class NotFoundError(AdapterError):
    """Raised when a requested resource does not exist (HTTP 404)."""


class ApiError(AdapterError):
    """Raised for any other non-success HTTP response."""

    def __init__(self, message: str, status_code: Optional[int] = None) -> None:
        super().__init__(message)
        self.status_code = status_code


class WebhookVerificationError(AdapterError):
    """Raised when an inbound webhook signature fails verification."""


class MappingError(AdapterError):
    """Raised when a provider payload cannot be mapped to the normalized model."""


__all__ = [
    "AdapterError",
    "AuthError",
    "RateLimitError",
    "NotFoundError",
    "ApiError",
    "WebhookVerificationError",
    "MappingError",
]
