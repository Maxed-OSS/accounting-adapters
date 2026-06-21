from decimal import Decimal

import pytest

from accounting_adapters import (
    AccountType,
    DocumentStatus,
    Invoice,
    JournalEntry,
    JournalLine,
    Provider,
)


def test_invoice_defaults_and_types():
    inv = Invoice(provider=Provider.XERO, source_id="i1", total=Decimal("100.00"))
    assert inv.status is DocumentStatus.UNKNOWN
    assert inv.line_items == []
    assert inv.total == Decimal("100.00")


def test_journal_entry_balanced_property():
    je = JournalEntry(
        provider=Provider.QUICKBOOKS,
        source_id="j1",
        lines=[
            JournalLine(debit=Decimal("100")),
            JournalLine(credit=Decimal("100")),
        ],
    )
    assert je.is_balanced is True

    unbalanced = JournalEntry(
        provider=Provider.QUICKBOOKS,
        source_id="j2",
        lines=[JournalLine(debit=Decimal("100")), JournalLine(credit=Decimal("90"))],
    )
    assert unbalanced.is_balanced is False


def test_extra_fields_are_rejected():
    with pytest.raises(Exception):
        Invoice(provider=Provider.XERO, source_id="i1", bogus_field=1)


def test_account_type_enum_values():
    assert AccountType.ASSET.value == "asset"
    assert AccountType("expense") is AccountType.EXPENSE
