from decimal import Decimal

from accounting_adapters import (
    DocumentStatus,
    Invoice,
    Provider,
    diff_invoices,
    render_report,
)


def _inv(provider, number, status, total, balance="0"):
    return Invoice(
        provider=provider,
        source_id=f"{provider.value}-{number}",
        number=number,
        status=status,
        total=Decimal(total),
        balance=Decimal(balance),
        currency="USD",
    )


def test_diff_in_sync():
    left = [_inv(Provider.QUICKBOOKS, "1001", DocumentStatus.PAID, "500")]
    right = [_inv(Provider.XERO, "1001", DocumentStatus.PAID, "500")]
    report = diff_invoices(left, right, left_label="qbo", right_label="xero")
    assert report.in_sync
    assert report.matched == 1
    assert not report.mismatched


def test_diff_reports_field_mismatch():
    left = [_inv(Provider.QUICKBOOKS, "1001", DocumentStatus.PAID, "500")]
    right = [_inv(Provider.XERO, "1001", DocumentStatus.OPEN, "500")]
    report = diff_invoices(left, right)
    assert not report.in_sync
    assert len(report.mismatched) == 1
    delta = report.mismatched[0].deltas[0]
    assert delta.field == "status"
    assert delta.left is DocumentStatus.PAID
    assert delta.right is DocumentStatus.OPEN


def test_diff_reports_only_one_side():
    left = [
        _inv(Provider.QUICKBOOKS, "1001", DocumentStatus.PAID, "500"),
        _inv(Provider.QUICKBOOKS, "1002", DocumentStatus.OPEN, "250"),
    ]
    right = [_inv(Provider.XERO, "1001", DocumentStatus.PAID, "500")]
    report = diff_invoices(left, right, left_label="qbo", right_label="xero")
    assert report.left_only == ["1002"]
    assert report.right_only == []
    assert report.matched == 1


def test_diff_treats_decimal_and_float_equal():
    left = [_inv(Provider.QUICKBOOKS, "1001", DocumentStatus.PAID, "500.00")]
    right = [_inv(Provider.XERO, "1001", DocumentStatus.PAID, "500")]
    report = diff_invoices(left, right)
    assert report.in_sync  # 500.00 == 500


def test_render_report_is_readable():
    left = [_inv(Provider.QUICKBOOKS, "1001", DocumentStatus.PAID, "500")]
    right = [_inv(Provider.XERO, "1001", DocumentStatus.OPEN, "480")]
    text = render_report(diff_invoices(left, right, left_label="qbo", right_label="xero"))
    assert "qbo vs xero" in text
    assert "1001" in text
    assert "status" in text
