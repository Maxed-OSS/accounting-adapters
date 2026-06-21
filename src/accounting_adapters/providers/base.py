"""Base provider adapter.

Defines the normalized read interface that every provider client implements.
Adapters are *read-only* with respect to the normalized model: they fetch
from the named public system and map onto the normalized schema. There is no
destination-ledger write path in this interface.
"""

from __future__ import annotations

from typing import Iterator, List

from ..models import (
    Bill,
    ChartOfAccounts,
    Customer,
    Invoice,
    JournalEntry,
    Provider,
    Transaction,
)
from ..transport import HttpTransport


class BaseAdapter:
    """Common surface shared by all provider adapters.

    Subclasses set :attr:`provider` and implement the ``list_*`` methods that
    make sense for their upstream system. Methods that an upstream does not
    support raise :class:`NotImplementedError`.
    """

    provider: Provider

    def __init__(self, transport: HttpTransport) -> None:
        self.transport = transport

    # The following return iterators so adapters can stream paginated results
    # without buffering the whole dataset in memory.

    def list_customers(self) -> Iterator[Customer]:
        raise NotImplementedError(f"{self.provider} does not support customers")

    def list_accounts(self) -> Iterator[ChartOfAccounts]:
        raise NotImplementedError(f"{self.provider} does not support chart of accounts")

    def list_invoices(self) -> Iterator[Invoice]:
        raise NotImplementedError(f"{self.provider} does not support invoices")

    def list_bills(self) -> Iterator[Bill]:
        raise NotImplementedError(f"{self.provider} does not support bills")

    def list_journal_entries(self) -> Iterator[JournalEntry]:
        raise NotImplementedError(f"{self.provider} does not support journal entries")

    def list_transactions(self) -> Iterator[Transaction]:
        raise NotImplementedError(f"{self.provider} does not support transactions")

    # Convenience eager collectors -------------------------------------------

    def all_customers(self) -> List[Customer]:
        return list(self.list_customers())

    def all_accounts(self) -> List[ChartOfAccounts]:
        return list(self.list_accounts())

    def all_invoices(self) -> List[Invoice]:
        return list(self.list_invoices())

    def all_bills(self) -> List[Bill]:
        return list(self.list_bills())

    def all_journal_entries(self) -> List[JournalEntry]:
        return list(self.list_journal_entries())

    def all_transactions(self) -> List[Transaction]:
        return list(self.list_transactions())


__all__ = ["BaseAdapter"]
