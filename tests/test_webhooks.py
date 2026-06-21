import pytest

from accounting_adapters.exceptions import WebhookVerificationError
from accounting_adapters.webhooks import (
    compute_hmac_sha256_base64,
    compute_hmac_sha256_hex,
    verify_billdotcom,
    verify_plaid,
    verify_quickbooks,
    verify_taxdome,
    verify_xero,
)

SECRET = "shhh-secret"
PAYLOAD = b'{"events":[{"resourceUrl":"/invoices/1"}]}'


def test_xero_roundtrip():
    sig = compute_hmac_sha256_base64(SECRET, PAYLOAD)
    assert verify_xero(PAYLOAD, sig, SECRET) is True


def test_quickbooks_roundtrip():
    sig = compute_hmac_sha256_base64(SECRET, PAYLOAD)
    assert verify_quickbooks(PAYLOAD, sig, SECRET) is True


def test_billdotcom_roundtrip():
    sig = compute_hmac_sha256_base64(SECRET, PAYLOAD)
    assert verify_billdotcom(PAYLOAD, sig, SECRET) is True


def test_taxdome_roundtrip():
    sig = compute_hmac_sha256_base64(SECRET, PAYLOAD)
    assert verify_taxdome(PAYLOAD, sig, SECRET) is True


def test_plaid_hex_roundtrip():
    sig = compute_hmac_sha256_hex(SECRET, PAYLOAD)
    assert verify_plaid(PAYLOAD, sig, SECRET) is True


@pytest.mark.parametrize(
    "verifier",
    [verify_xero, verify_quickbooks, verify_billdotcom, verify_taxdome],
)
def test_base64_verifiers_reject_bad_signature(verifier):
    with pytest.raises(WebhookVerificationError):
        verifier(PAYLOAD, "not-the-right-signature", SECRET)


def test_plaid_rejects_bad_signature():
    with pytest.raises(WebhookVerificationError):
        verify_plaid(PAYLOAD, "deadbeef", SECRET)


def test_string_payload_accepted():
    sig = compute_hmac_sha256_base64(SECRET, "hello")
    assert verify_xero("hello", sig, SECRET) is True
