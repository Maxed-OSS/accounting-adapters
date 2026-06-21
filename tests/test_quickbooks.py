from decimal import Decimal

from accounting_adapters import AccountType, DocumentStatus, Provider, QuickBooksAdapter

from . import fixtures


def _adapter(make_fake, pages):
    transport = make_fake(pages)
    return QuickBooksAdapter("realm-123", "tok", transport=transport)


def test_customers_mapping(make_fake):
    # Second page empty-ish to stop pagination quickly.
    adapter = _adapter(make_fake, [fixtures.QBO_CUSTOMERS_PAGE])
    customers = adapter.all_customers()
    assert len(customers) == 1
    c = customers[0]
    assert c.provider is Provider.QUICKBOOKS
    assert c.source_id == "1"
    assert c.name == "Acme Widgets LLC"
    assert c.email == "ap@acme-widgets.example"
    assert c.balance == Decimal("1250.00")


def test_accounts_mapping(make_fake):
    adapter = _adapter(make_fake, [fixtures.QBO_ACCOUNTS_PAGE])
    accounts = adapter.all_accounts()
    by_name = {a.name: a for a in accounts}
    assert by_name["Checking"].account_type is AccountType.ASSET
    assert by_name["Consulting Income"].account_type is AccountType.INCOME
    assert by_name["Checking"].code == "1000"


def test_invoice_mapping_and_status(make_fake):
    adapter = _adapter(make_fake, [fixtures.QBO_INVOICES_PAGE])
    inv = adapter.all_invoices()[0]
    assert inv.source_id == "130"
    assert inv.number == "1037"
    assert inv.customer_source_id == "1"
    assert inv.total == Decimal("500.00")
    assert inv.status is DocumentStatus.OPEN  # balance == total
    assert len(inv.line_items) == 1
    assert inv.line_items[0].account_source_id == "60"
    assert inv.line_items[0].quantity == Decimal("5")


def test_bill_mapping_paid(make_fake):
    adapter = _adapter(make_fake, [fixtures.QBO_BILLS_PAGE])
    bill = adapter.all_bills()[0]
    assert bill.vendor_source_id == "7"
    assert bill.status is DocumentStatus.PAID  # balance == 0
    assert bill.line_items[0].account_source_id == "80"


def test_query_pagination_stops_on_short_page(make_fake):
    # page_size default 100, single short page => one query call only.
    transport = make_fake([fixtures.QBO_CUSTOMERS_PAGE])
    adapter = QuickBooksAdapter("realm-123", "tok", transport=transport)
    adapter.all_customers()
    assert len(transport.calls) == 1
    assert "SELECT * FROM Customer" in transport.calls[0]["params"]["query"]
