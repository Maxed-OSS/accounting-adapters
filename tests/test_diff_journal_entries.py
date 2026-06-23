import datetime as dt
from decimal import Decimal

from accounting_adapters import (
    JournalEntry,
    JournalLine,
    Provider,
    diff_journal_entries,
)


def _entry(provider, source_id, lines, *, entry_date=None, memo=None, currency="USD"):
    return JournalEntry(
        provider=provider,
        source_id=source_id,
        entry_date=entry_date or dt.date(2024, 1, 31),
        memo=memo,
        currency=currency,
        lines=[JournalLine(debit=Decimal(d), credit=Decimal(c)) for d, c in lines],
    )


def test_journal_entries_in_sync():
    left = [_entry(Provider.XERO, "JE-1", [("100", "0"), ("0", "100")])]
    right = [_entry(Provider.QUICKBOOKS, "JE-1", [("100", "0"), ("0", "100")])]
    report = diff_journal_entries(left, right, left_label="xero", right_label="qbo")
    assert report.in_sync
    assert report.matched == 1


def test_reordered_and_resplit_lines_still_match():
    # Same net debits/credits, different line shape -> should match.
    left = [_entry(Provider.XERO, "JE-2", [("100", "0"), ("0", "100")])]
    right = [_entry(Provider.QUICKBOOKS, "JE-2", [("0", "100"), ("60", "0"), ("40", "0")])]
    report = diff_journal_entries(left, right)
    assert report.in_sync


def test_total_mismatch_is_reported():
    left = [_entry(Provider.XERO, "JE-3", [("100", "0"), ("0", "100")])]
    right = [_entry(Provider.QUICKBOOKS, "JE-3", [("150", "0"), ("0", "150")])]
    report = diff_journal_entries(left, right)
    assert not report.in_sync
    fields = {d.field for m in report.mismatched for d in m.deltas}
    assert "total_debit" in fields
    assert "total_credit" in fields


def test_memo_and_date_mismatch_reported():
    left = [_entry(Provider.XERO, "JE-4", [("10", "0"), ("0", "10")], memo="Accrual")]
    right = [
        _entry(
            Provider.QUICKBOOKS,
            "JE-4",
            [("10", "0"), ("0", "10")],
            memo="Reversal",
            entry_date=dt.date(2024, 2, 1),
        )
    ]
    report = diff_journal_entries(left, right)
    fields = {d.field for m in report.mismatched for d in m.deltas}
    assert {"memo", "entry_date"} <= fields


def test_only_on_one_side():
    left = [_entry(Provider.XERO, "JE-5", [("10", "0"), ("0", "10")])]
    report = diff_journal_entries(left, [], left_label="xero", right_label="qbo")
    assert report.left_only == ["JE-5"]
    assert report.right_only == []


def test_normalize_value_handles_bool_flags():
    # Regression: bool is a subclass of int, so diffing a boolean field such as
    # is_active / pending must not be coerced through Decimal("True").
    from accounting_adapters.diff import _normalize_value

    assert _normalize_value(True) is True
    assert _normalize_value(False) is False
    # Numbers still fold to Decimal so 500 == 500.00 across providers.
    from decimal import Decimal as D

    assert _normalize_value(500) == D("500")
    assert _normalize_value(500.0) == D("500")
