from decimal import Decimal

from accounting_adapters import DocumentStatus, Provider, TaxDomeAdapter

from . import fixtures


def _adapter(make_fake, pages):
    return TaxDomeAdapter("tok", transport=make_fake(pages))


def test_account_mapping(make_fake):
    adapter = _adapter(make_fake, [fixtures.TAXDOME_ACCOUNTS_PAGE])
    c = adapter.all_customers()[0]
    assert c.provider is Provider.TAXDOME
    assert c.source_id == "501"
    assert c.name == "Wayne Enterprises"


def test_invoice_mapping_partial(make_fake):
    adapter = _adapter(make_fake, [fixtures.TAXDOME_INVOICES_PAGE])
    inv = adapter.all_invoices()[0]
    assert inv.customer_source_id == "501"
    assert inv.status is DocumentStatus.PARTIALLY_PAID
    assert inv.total == Decimal("2500.00")
    assert inv.balance == Decimal("1000.00")
    assert inv.line_items[0].amount == Decimal("2500.00")


def test_pagination_respects_total_pages(make_fake):
    transport = make_fake([fixtures.TAXDOME_ACCOUNTS_PAGE])
    adapter = TaxDomeAdapter("tok", transport=transport)
    adapter.all_customers()
    # total_pages == 1, so exactly one request.
    assert len(transport.calls) == 1
