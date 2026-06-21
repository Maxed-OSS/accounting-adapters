from datetime import date
from decimal import Decimal

from accounting_adapters import DocumentStatus, FreshBooksAdapter, Provider

from . import fixtures


def _adapter(make_fake, pages):
    return FreshBooksAdapter("acct-1", "tok", transport=make_fake(pages))


def test_client_mapping(make_fake):
    adapter = _adapter(make_fake, [fixtures.FRESHBOOKS_CLIENTS_PAGE])
    c = adapter.all_customers()[0]
    assert c.provider is Provider.FRESHBOOKS
    assert c.source_id == "31123"
    assert c.name == "Stark Industries"  # organization wins over person name
    assert c.email == "ap@stark.example"
    assert c.is_active is True  # vis_state 0
    assert c.balance == Decimal("1499.50")  # money object unwrapped


def test_invoice_mapping_money_objects_and_status(make_fake):
    adapter = _adapter(make_fake, [fixtures.FRESHBOOKS_INVOICES_PAGE])
    inv = adapter.all_invoices()[0]
    assert inv.source_id == "778001"
    assert inv.number == "0000031"
    assert inv.customer_source_id == "31123"
    assert inv.status is DocumentStatus.PARTIALLY_PAID  # v3_status "partial"
    assert inv.total == Decimal("3200.00")
    assert inv.balance == Decimal("1200.00")
    assert inv.issue_date == date(2026, 5, 12)
    assert inv.line_items[0].unit_amount == Decimal("3200.00")


def test_pagination_stops_on_pages_meta(make_fake):
    transport = make_fake([fixtures.FRESHBOOKS_CLIENTS_PAGE])
    adapter = FreshBooksAdapter("acct-1", "tok", transport=transport)
    adapter.all_customers()
    # pages == 1 in meta → exactly one request, no over-fetch.
    assert len(transport.calls) == 1
    assert transport.calls[0]["params"]["page"] == 1
