"""Tests for diff_accounts and diff_transactions."""

from decimal import Decimal

from accounting_adapters import (
    AccountType,
    ChartOfAccounts,
    Provider,
    Transaction,
    diff_accounts,
    diff_transactions,
)


def _acct(provider, code, name, account_type=AccountType.OTHER, is_active=True):
    return ChartOfAccounts(
        provider=provider,
        source_id=f"{provider.value}-{code}",
        code=code,
        name=name,
        account_type=account_type,
        currency="USD",
        is_active=is_active,
    )


def _txn(provider, source_id, amount, description="", pending=False):
    return Transaction(
        provider=provider,
        source_id=source_id,
        amount=Decimal(amount),
        currency="USD",
        description=description,
        pending=pending,
    )


def test_diff_accounts_in_sync_on_code():
    left = [_acct(Provider.QUICKBOOKS, "4000", "Sales", AccountType.OTHER)]
    right = [_acct(Provider.XERO, "4000", "Sales", AccountType.OTHER)]
    report = diff_accounts(left, right, left_label="qbo", right_label="xero")
    assert report.in_sync
    assert report.matched == 1


def test_diff_accounts_reports_name_and_active_mismatch():
    left = [_acct(Provider.QUICKBOOKS, "6000", "Office Supplies", is_active=True)]
    right = [_acct(Provider.XERO, "6000", "Office Expenses", is_active=False)]
    report = diff_accounts(left, right)
    assert not report.in_sync
    assert report.mismatched_count == 1
    changed = {d.field for d in report.mismatched[0].deltas}
    assert changed == {"name", "is_active"}


def test_diff_accounts_left_only_and_right_only():
    left = [_acct(Provider.QUICKBOOKS, "1000", "Cash")]
    right = [_acct(Provider.XERO, "2000", "Accounts Payable")]
    report = diff_accounts(left, right)
    assert report.left_only == ["1000"]
    assert report.right_only == ["2000"]


def test_diff_accounts_falls_back_to_name_when_no_code():
    left = [ChartOfAccounts(provider=Provider.WAVE, source_id="w-1", name="Cash")]
    right = [ChartOfAccounts(provider=Provider.PLAID, source_id="p-1", name="cash")]
    report = diff_accounts(left, right)
    assert report.in_sync


def test_diff_transactions_in_sync_on_source_id():
    left = [_txn(Provider.PLAID, "txn-1", "-25.00", "Coffee")]
    right = [_txn(Provider.QUICKBOOKS, "txn-1", "-25.00", "Coffee")]
    report = diff_transactions(left, right)
    assert report.in_sync
    assert report.matched == 1


def test_diff_transactions_reports_amount_mismatch():
    left = [_txn(Provider.PLAID, "txn-9", "-25.00", "Coffee")]
    right = [_txn(Provider.QUICKBOOKS, "txn-9", "-30.00", "Coffee")]
    report = diff_transactions(left, right)
    assert not report.in_sync
    delta = report.mismatched[0].deltas[0]
    assert delta.field == "amount"
    assert delta.left == Decimal("-25.00")
    assert delta.right == Decimal("-30.00")


def test_diff_transactions_custom_key():
    left = [_txn(Provider.PLAID, "a", "-10.00", "Lunch")]
    right = [_txn(Provider.PLAID, "b", "-10.00", "Lunch")]
    # Join on description instead of source_id.
    report = diff_transactions(left, right, key=lambda t: t.description.lower())
    assert report.in_sync
