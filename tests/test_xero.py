from datetime import date
from decimal import Decimal

from accounting_adapters import AccountType, DocumentStatus, Provider, XeroAdapter

from . import fixtures


def _adapter(make_fake, pages):
    return XeroAdapter("tenant-1", "tok", transport=make_fake(pages))


def test_contacts_mapping(make_fake):
    adapter = _adapter(make_fake, [fixtures.XERO_CONTACTS_PAGE])
    c = adapter.all_customers()[0]
    assert c.provider is Provider.XERO
    assert c.source_id == "c1"
    assert c.name == "Globex Corp"
    assert c.phone == "5550142"
    assert c.balance == Decimal("980.0")


def test_accounts_mapping(make_fake):
    adapter = _adapter(make_fake, [fixtures.XERO_ACCOUNTS])
    a = adapter.all_accounts()[0]
    assert a.account_type is AccountType.INCOME
    assert a.code == "200"


def test_invoice_partial_paid_and_date(make_fake):
    adapter = _adapter(make_fake, [fixtures.XERO_INVOICES_PAGE])
    inv = adapter.all_invoices()[0]
    assert inv.source_id == "i1"
    assert inv.status is DocumentStatus.PARTIALLY_PAID  # AmountDue < Total
    assert inv.issue_date == date(2026, 5, 10)
    assert inv.total == Decimal("1100.0")


def test_bill_filtered_from_accpay(make_fake):
    adapter = _adapter(make_fake, [fixtures.XERO_INVOICES_PAGE])
    bills = adapter.all_bills()
    assert len(bills) == 1
    assert bills[0].source_id == "b1"
    assert bills[0].status is DocumentStatus.PAID


def test_journal_debit_credit_split(make_fake):
    adapter = _adapter(make_fake, [fixtures.XERO_JOURNALS_PAGE])
    je = adapter.all_journal_entries()[0]
    assert je.is_balanced
    debits = [ln for ln in je.lines if ln.debit > 0]
    credits = [ln for ln in je.lines if ln.credit > 0]
    assert debits[0].debit == Decimal("1000.0")
    assert credits[0].credit == Decimal("1000.0")
