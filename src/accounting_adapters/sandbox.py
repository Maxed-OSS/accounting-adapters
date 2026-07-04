"""Zero-credential synthetic fixtures for the ``list`` and ``diff`` CLIs.

Everything here is fake, deterministic, and in-process: no network, no API
keys, no real data. The two synthetic providers (``quickbooks`` and ``xero``)
are seeded so a cross-provider diff shows realistic drift, for example an
invoice that is paid in one system but still open in the other, and a record
that exists on only one side. This lets anyone try the normalized model and the
diff engine before wiring up a single credential.
"""

from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal
from typing import Callable, Dict, List

from .models import (
    Bill,
    ChartOfAccounts,
    Customer,
    DocumentStatus,
    AccountType,
    Invoice,
    JournalEntry,
    JournalLine,
    Provider,
    Transaction,
)

RESOURCES = (
    "invoices",
    "bills",
    "customers",
    "accounts",
    "transactions",
    "journal_entries",
)

SANDBOX_PROVIDERS = ("quickbooks", "xero")


def _invoices(provider: Provider) -> List[Invoice]:
    # Invoice 1037: paid in QuickBooks, still open in Xero (drift). Invoice 1038
    # exists only in QuickBooks. Xero has invoice 1039 the other lacks.
    if provider is Provider.QUICKBOOKS:
        return [
            Invoice(provider=provider, source_id="130", number="1037",
                    status=DocumentStatus.PAID, currency="USD",
                    issue_date=date(2026, 5, 1), total=Decimal("500.00"),
                    balance=Decimal("0.00")),
            Invoice(provider=provider, source_id="131", number="1038",
                    status=DocumentStatus.OPEN, currency="USD",
                    issue_date=date(2026, 5, 4), total=Decimal("275.00"),
                    balance=Decimal("275.00")),
        ]
    return [
        Invoice(provider=provider, source_id="i1", number="1037",
                status=DocumentStatus.OPEN, currency="USD",
                issue_date=date(2026, 5, 1), total=Decimal("500.00"),
                balance=Decimal("500.00")),
        Invoice(provider=provider, source_id="i9", number="1039",
                status=DocumentStatus.OPEN, currency="USD",
                issue_date=date(2026, 5, 6), total=Decimal("120.00"),
                balance=Decimal("120.00")),
    ]


def _bills(provider: Provider) -> List[Bill]:
    if provider is Provider.QUICKBOOKS:
        return [
            Bill(provider=provider, source_id="b1", number="V-900",
                 status=DocumentStatus.OPEN, currency="USD",
                 total=Decimal("1200.00"), balance=Decimal("1200.00")),
        ]
    return [
        Bill(provider=provider, source_id="bx1", number="V-900",
             status=DocumentStatus.PAID, currency="USD",
             total=Decimal("1200.00"), balance=Decimal("0.00")),
    ]


def _customers(provider: Provider) -> List[Customer]:
    if provider is Provider.QUICKBOOKS:
        return [
            Customer(provider=provider, source_id="c1", name="Acme LLC",
                     email="ap@acme.example", is_active=True,
                     balance=Decimal("500.00")),
            Customer(provider=provider, source_id="c2", name="Globex",
                     email="billing@globex.example", is_active=True),
        ]
    return [
        Customer(provider=provider, source_id="cx1", name="Acme LLC",
                 email="ap@acme.example", is_active=True,
                 balance=Decimal("0.00")),
    ]


def _accounts(provider: Provider) -> List[ChartOfAccounts]:
    if provider is Provider.QUICKBOOKS:
        return [
            ChartOfAccounts(provider=provider, source_id="a1", name="Cash",
                            account_type=AccountType.ASSET, code="1000"),
            ChartOfAccounts(provider=provider, source_id="a2", name="Office Supplies",
                            account_type=AccountType.EXPENSE, code="6000"),
        ]
    return [
        ChartOfAccounts(provider=provider, source_id="ax1", name="cash",
                        account_type=AccountType.ASSET, code="1000"),
        ChartOfAccounts(provider=provider, source_id="ax2", name="Office Expenses",
                        account_type=AccountType.EXPENSE, code="6000"),
    ]


def _transactions(provider: Provider) -> List[Transaction]:
    if provider is Provider.QUICKBOOKS:
        return [
            Transaction(provider=provider, source_id="t1",
                        posted_at=datetime(2026, 5, 2, 12, 0), amount=Decimal("-42.00"),
                        currency="USD", description="Coffee Shop", pending=False),
        ]
    return [
        Transaction(provider=provider, source_id="t1",
                    posted_at=datetime(2026, 5, 2, 12, 0), amount=Decimal("-42.00"),
                    currency="USD", description="Coffee Shop", pending=True),
    ]


def _journal_entries(provider: Provider) -> List[JournalEntry]:
    lines = [
        JournalLine(account_source_id="6000", debit=Decimal("100.00"), credit=Decimal("0")),
        JournalLine(account_source_id="1000", debit=Decimal("0"), credit=Decimal("100.00")),
    ]
    if provider is Provider.QUICKBOOKS:
        return [
            JournalEntry(provider=provider, source_id="je1", entry_date=date(2026, 5, 3),
                         memo="Reclass supplies", currency="USD", lines=lines),
        ]
    return [
        JournalEntry(provider=provider, source_id="je1", entry_date=date(2026, 5, 3),
                     memo="Reclass office supplies", currency="USD", lines=lines),
    ]


_BUILDERS: Dict[str, Callable[[Provider], List[object]]] = {
    "invoices": _invoices,
    "bills": _bills,
    "customers": _customers,
    "accounts": _accounts,
    "transactions": _transactions,
    "journal_entries": _journal_entries,
}


def sandbox_records(provider: str, resource: str) -> List[object]:
    """Return the synthetic normalized records for a provider and resource."""
    if resource not in _BUILDERS:
        raise ValueError(
            f"unknown resource {resource!r}; choose from {', '.join(RESOURCES)}"
        )
    try:
        prov = Provider(provider)
    except ValueError as exc:
        raise ValueError(
            f"unknown sandbox provider {provider!r}; choose from "
            f"{', '.join(SANDBOX_PROVIDERS)}"
        ) from exc
    return _BUILDERS[resource](prov)
