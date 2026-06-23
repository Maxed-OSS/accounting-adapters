"""End-to-end example: pull invoices from two providers, normalize, diff.

This is the library's headline use case in ~40 lines. We read invoices from
two *different* accounting systems (QuickBooks Online and Xero), each of which
has its own wire shape, status vocabulary, and money format. Because every
adapter maps onto the same normalized model, comparing the two systems is a
single call to :func:`accounting_adapters.diff_invoices` -- no per-provider
reconciliation code.

This runs entirely offline. It uses the package's :class:`FakeTransport`
(the same queue-driven fake the test suite uses) with synthetic fixtures, so
there is no network access and no credentials. In real use you would pass a
live access token instead of a ``transport=`` and let the adapter call the
provider's API.

Run:  python examples/diff_two_providers.py
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

# Make the in-repo package and fixtures importable when run from a checkout.
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT))

from accounting_adapters import (  # noqa: E402
    QuickBooksAdapter,
    XeroAdapter,
    diff_invoices,
    render_report,
)
from accounting_adapters.transport import HttpTransport  # noqa: E402


class FakeTransport(HttpTransport):
    """Return pre-queued payloads instead of hitting the network."""

    def __init__(self, responses):
        super().__init__("https://offline.invalid")
        self._responses = list(responses)

    def request(self, *args, **kwargs):
        return self._responses.pop(0) if self._responses else {}


# Two synthetic invoice payloads describing the SAME invoice "1037", but the
# Xero copy is still showing it OPEN while QuickBooks shows it PAID -- exactly
# the kind of drift this library makes visible.
QBO_INVOICES = {
    "QueryResponse": {
        "Invoice": [
            {
                "Id": "130",
                "DocNumber": "1037",
                "TxnDate": "2026-05-01",
                "TotalAmt": "500.00",
                "Balance": "0.00",  # paid in full upstream
                "CurrencyRef": {"value": "USD"},
                "CustomerRef": {"value": "1"},
                "Line": [],
            },
            {
                "Id": "131",
                "DocNumber": "1038",
                "TxnDate": "2026-05-04",
                "TotalAmt": "275.00",
                "Balance": "275.00",
                "CurrencyRef": {"value": "USD"},
                "CustomerRef": {"value": "2"},
                "Line": [],
            },
        ],
        "maxResults": 2,
    }
}

XERO_INVOICES = {
    "Invoices": [
        {
            "InvoiceID": "i1",
            "Type": "ACCREC",
            "InvoiceNumber": "1037",
            "Status": "AUTHORISED",  # still open in Xero
            "CurrencyCode": "USD",
            "DateString": "2026-05-01T00:00:00",
            "Total": 500.00,
            "AmountDue": 500.00,
            "Contact": {"ContactID": "c1"},
            "LineItems": [],
        }
        # note: invoice 1038 is missing on the Xero side
    ]
}


def main() -> None:
    qbo = QuickBooksAdapter(
        "realm-demo", "fake-token", transport=FakeTransport([QBO_INVOICES])
    )
    xero = XeroAdapter(
        "tenant-demo", "fake-token", transport=FakeTransport([XERO_INVOICES])
    )

    qbo_invoices = qbo.all_invoices()
    xero_invoices = xero.all_invoices()

    print("Normalized invoices read from each provider:")
    print(f"{'PROVIDER':<12}{'NUMBER':<10}{'STATUS':<18}{'TOTAL':>10}")
    print("-" * 50)
    for inv in qbo_invoices + xero_invoices:
        print(
            f"{inv.provider.value:<12}"
            f"{(inv.number or '-'):<10}"
            f"{inv.status.value:<18}"
            f"{str(inv.total):>10}"
        )

    print("\nCross-provider diff (join on invoice number):")
    report = diff_invoices(
        qbo_invoices, xero_invoices, left_label="quickbooks", right_label="xero"
    )
    print(render_report(report))

    # Machine-readable form: emit the same diff as JSON for a CLI / API caller.
    print("\nMachine-readable diff (report.to_dict() -> JSON):")
    print(json.dumps(report.to_dict(), indent=2))


if __name__ == "__main__":
    main()
