"""Example: read invoices from two providers and print them with one schema.

This example uses the queue-driven fake transport from the test suite so it
runs offline with no credentials. In real use you would construct the adapter
with a live access token and let it talk to the provider's API.

Run:  python examples/normalize_invoices.py
"""

from __future__ import annotations

import sys
from pathlib import Path

# Make the in-repo package and fixtures importable when run from a checkout.
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT))

from accounting_adapters import QuickBooksAdapter, XeroAdapter  # noqa: E402
from accounting_adapters.transport import HttpTransport  # noqa: E402
from tests import fixtures  # noqa: E402


class _ReplayTransport(HttpTransport):
    """Returns canned payloads instead of hitting the network."""

    def __init__(self, payloads):
        super().__init__("https://example.invalid")
        self._payloads = list(payloads)

    def request(self, *args, **kwargs):
        return self._payloads.pop(0) if self._payloads else {}


def main() -> None:
    qbo = QuickBooksAdapter(
        "realm-demo", "fake-token",
        transport=_ReplayTransport([fixtures.QBO_INVOICES_PAGE]),
    )
    xero = XeroAdapter(
        "tenant-demo", "fake-token",
        transport=_ReplayTransport([fixtures.XERO_INVOICES_PAGE]),
    )

    invoices = qbo.all_invoices() + xero.all_invoices()

    print(f"{'PROVIDER':<12}{'NUMBER':<12}{'STATUS':<18}{'TOTAL':>10}")
    print("-" * 52)
    for inv in invoices:
        print(
            f"{inv.provider.value:<12}"
            f"{(inv.number or '—'):<12}"
            f"{inv.status.value:<18}"
            f"{str(inv.total):>10}"
        )


if __name__ == "__main__":
    main()
