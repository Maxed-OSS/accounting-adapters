from datetime import date
from decimal import Decimal

from accounting_adapters import DocumentStatus, Provider, WaveAdapter

from . import fixtures


def _adapter(make_fake, pages):
    return WaveAdapter("biz-1", "tok", transport=make_fake(pages))


def test_customer_mapping(make_fake):
    adapter = _adapter(make_fake, [fixtures.WAVE_CUSTOMERS_PAGE])
    c = adapter.all_customers()[0]
    assert c.provider is Provider.WAVE
    assert c.source_id == "Q3VzdG9tZXI6MQ=="
    assert c.name == "Umbrella Corp"
    assert c.currency == "USD"
    assert c.balance == Decimal("725.00")


def test_invoice_mapping(make_fake):
    adapter = _adapter(make_fake, [fixtures.WAVE_INVOICES_PAGE])
    inv = adapter.all_invoices()[0]
    assert inv.number == "INV-2026-0099"
    assert inv.status is DocumentStatus.PARTIALLY_PAID
    assert inv.customer_source_id == "Q3VzdG9tZXI6MQ=="
    assert inv.total == Decimal("1800.00")
    assert inv.balance == Decimal("800.00")
    assert inv.issue_date == date(2026, 5, 18)
    assert inv.line_items[0].amount == Decimal("1800.00")


def test_graphql_query_posts_business_id(make_fake):
    transport = make_fake([fixtures.WAVE_INVOICES_PAGE])
    adapter = WaveAdapter("biz-42", "tok", transport=transport)
    adapter.all_invoices()
    call = transport.calls[0]
    assert call["method"] == "POST"
    assert call["path"] == "/graphql/public"
    assert call["json"]["variables"]["businessId"] == "biz-42"
