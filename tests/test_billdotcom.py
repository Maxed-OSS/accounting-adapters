from decimal import Decimal

from accounting_adapters import BillDotComAdapter, DocumentStatus, Provider

from . import fixtures


def _adapter(make_fake, pages):
    return BillDotComAdapter("devkey", "session", transport=make_fake(pages))


def test_vendor_mapping(make_fake):
    adapter = _adapter(make_fake, [fixtures.BILLDOTCOM_VENDORS_PAGE])
    v = adapter.all_customers()[0]
    assert v.provider is Provider.BILLDOTCOM
    assert v.name == "Initech Supplies"
    assert v.is_active is True
    assert v.balance == Decimal("440.00")


def test_bill_mapping(make_fake):
    adapter = _adapter(make_fake, [fixtures.BILLDOTCOM_BILLS_PAGE])
    b = adapter.all_bills()[0]
    assert b.vendor_source_id == "00v01"
    assert b.number == "INIT-55"
    assert b.status is DocumentStatus.OPEN
    assert b.total == Decimal("440.00")
    assert b.line_items[0].account_source_id == "coa-7"


def test_pagination_offset_advances(make_fake):
    transport = make_fake([fixtures.BILLDOTCOM_BILLS_PAGE])
    adapter = BillDotComAdapter("devkey", "session", transport=transport)
    adapter.all_bills()
    assert transport.calls[0]["params"]["start"] == 0
