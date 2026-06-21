from datetime import datetime
from decimal import Decimal

from accounting_adapters import PlaidAdapter, Provider

from . import fixtures


def _adapter(make_fake, pages):
    return PlaidAdapter(
        "client", "secret", "access-token", transport=make_fake(pages)
    )


def test_transaction_mapping(make_fake):
    adapter = _adapter(make_fake, [fixtures.PLAID_TRANSACTIONS_PAGE])
    txns = adapter.all_transactions()
    assert len(txns) == 2
    t = txns[0]
    assert t.provider is Provider.PLAID
    assert t.source_id == "txn-1"
    assert t.amount == Decimal("12.34")
    assert t.category == "FOOD_AND_DRINK"
    assert isinstance(t.posted_at, datetime)


def test_legacy_category_fallback(make_fake):
    adapter = _adapter(make_fake, [fixtures.PLAID_TRANSACTIONS_PAGE])
    txns = adapter.all_transactions()
    payroll = txns[1]
    assert payroll.category == "Transfer"
    assert payroll.pending is True
    assert payroll.amount == Decimal("-2000.00")


def test_credentials_in_request_body(make_fake):
    transport = make_fake([fixtures.PLAID_TRANSACTIONS_PAGE])
    adapter = PlaidAdapter("client", "secret", "access-token", transport=transport)
    adapter.all_transactions()
    body = transport.calls[0]["json"]
    assert body["client_id"] == "client"
    assert body["secret"] == "secret"
    assert body["access_token"] == "access-token"
