"""Webhook signature verification helpers.

Each public provider signs its outbound webhooks differently. These helpers
implement the documented verification scheme for each supported provider and
raise :class:`~accounting_adapters.exceptions.WebhookVerificationError` on a
mismatch. All comparisons are constant-time.

Only signature *verification* is implemented here — there is no outbound
event emission or write path.
"""

from __future__ import annotations

import base64
import hashlib
import hmac
from typing import Union

from .exceptions import WebhookVerificationError

BytesOrStr = Union[bytes, str]


def _as_bytes(value: BytesOrStr) -> bytes:
    return value.encode("utf-8") if isinstance(value, str) else value


def compute_hmac_sha256_base64(secret: BytesOrStr, payload: BytesOrStr) -> str:
    """Return the base64-encoded HMAC-SHA256 of ``payload`` under ``secret``.

    This is the scheme used by Xero (``x-xero-signature``) and Bill.com.
    """
    digest = hmac.new(_as_bytes(secret), _as_bytes(payload), hashlib.sha256).digest()
    return base64.b64encode(digest).decode("ascii")


def compute_hmac_sha256_hex(secret: BytesOrStr, payload: BytesOrStr) -> str:
    """Return the hex-encoded HMAC-SHA256 of ``payload`` under ``secret``.

    This is the scheme used by QuickBooks Online (``intuit-signature`` is
    base64; many other Intuit verifiers and Plaid-style hooks use hex).
    """
    return hmac.new(_as_bytes(secret), _as_bytes(payload), hashlib.sha256).hexdigest()


def verify_xero(payload: BytesOrStr, signature: str, webhook_key: BytesOrStr) -> bool:
    """Verify a Xero webhook (``x-xero-signature``, base64 HMAC-SHA256).

    Raises :class:`WebhookVerificationError` on mismatch; returns ``True`` on
    success.
    """
    expected = compute_hmac_sha256_base64(webhook_key, payload)
    if not hmac.compare_digest(expected, signature or ""):
        raise WebhookVerificationError("Xero webhook signature mismatch")
    return True


def verify_quickbooks(
    payload: BytesOrStr, signature: str, verifier_token: BytesOrStr
) -> bool:
    """Verify a QuickBooks Online webhook (``intuit-signature``, base64 HMAC-SHA256)."""
    expected = compute_hmac_sha256_base64(verifier_token, payload)
    if not hmac.compare_digest(expected, signature or ""):
        raise WebhookVerificationError("QuickBooks webhook signature mismatch")
    return True


def verify_billdotcom(
    payload: BytesOrStr, signature: str, signing_secret: BytesOrStr
) -> bool:
    """Verify a Bill.com webhook (base64 HMAC-SHA256)."""
    expected = compute_hmac_sha256_base64(signing_secret, payload)
    if not hmac.compare_digest(expected, signature or ""):
        raise WebhookVerificationError("Bill.com webhook signature mismatch")
    return True


def verify_plaid(
    payload: BytesOrStr, signature_hex: str, webhook_secret: BytesOrStr
) -> bool:
    """Verify a Plaid-style webhook body using hex HMAC-SHA256.

    Note: Plaid's production scheme is a JWT in ``plaid-verification`` whose
    signed body hash you compare to ``sha256(body)``. For environments that
    use a shared-secret HMAC body signature, this helper performs the
    constant-time hex comparison.
    """
    expected = compute_hmac_sha256_hex(webhook_secret, payload)
    if not hmac.compare_digest(expected, signature_hex or ""):
        raise WebhookVerificationError("Plaid webhook signature mismatch")
    return True


def verify_taxdome(
    payload: BytesOrStr, signature: str, signing_secret: BytesOrStr
) -> bool:
    """Verify a TaxDome webhook (base64 HMAC-SHA256)."""
    expected = compute_hmac_sha256_base64(signing_secret, payload)
    if not hmac.compare_digest(expected, signature or ""):
        raise WebhookVerificationError("TaxDome webhook signature mismatch")
    return True


def verify_freshbooks(
    payload: BytesOrStr, signature_hex: str, verifier: BytesOrStr
) -> bool:
    """Verify a FreshBooks webhook (``X-FreshBooks-Hmac-SHA256``, hex HMAC-SHA256)."""
    expected = compute_hmac_sha256_hex(verifier, payload)
    if not hmac.compare_digest(expected, signature_hex or ""):
        raise WebhookVerificationError("FreshBooks webhook signature mismatch")
    return True


def verify_wave(
    payload: BytesOrStr, signature: str, signing_secret: BytesOrStr
) -> bool:
    """Verify a Wave webhook (base64 HMAC-SHA256 of the raw body)."""
    expected = compute_hmac_sha256_base64(signing_secret, payload)
    if not hmac.compare_digest(expected, signature or ""):
        raise WebhookVerificationError("Wave webhook signature mismatch")
    return True


__all__ = [
    "compute_hmac_sha256_base64",
    "compute_hmac_sha256_hex",
    "verify_xero",
    "verify_quickbooks",
    "verify_billdotcom",
    "verify_plaid",
    "verify_taxdome",
    "verify_freshbooks",
    "verify_wave",
]
