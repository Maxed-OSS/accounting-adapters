"""Normalized accounting data model.

A single provider-agnostic representation of the core objects exposed by
public accounting and banking APIs. Every provider adapter maps its own
wire shape onto these models so that downstream code can read one schema
regardless of source.

These models describe data *read from* the named public systems only.
There is intentionally no destination-ledger / write-back model here.
"""

from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal
from enum import Enum
from typing import List, Optional

from pydantic import BaseModel, ConfigDict, Field


class Provider(str, Enum):
    """Supported upstream public accounting / banking systems."""

    QUICKBOOKS = "quickbooks"
    XERO = "xero"
    BILLDOTCOM = "billdotcom"
    TAXDOME = "taxdome"
    PLAID = "plaid"
    FRESHBOOKS = "freshbooks"
    WAVE = "wave"


class AccountType(str, Enum):
    """Normalized chart-of-accounts classification."""

    ASSET = "asset"
    LIABILITY = "liability"
    EQUITY = "equity"
    INCOME = "income"
    EXPENSE = "expense"
    OTHER = "other"


class DocumentStatus(str, Enum):
    """Normalized lifecycle status for invoices and bills."""

    DRAFT = "draft"
    OPEN = "open"
    PARTIALLY_PAID = "partially_paid"
    PAID = "paid"
    VOID = "void"
    OVERDUE = "overdue"
    UNKNOWN = "unknown"


class _Base(BaseModel):
    """Common config for all normalized models."""

    model_config = ConfigDict(extra="forbid", frozen=False)

    provider: Provider = Field(..., description="Upstream system this record came from.")
    source_id: str = Field(..., description="Primary identifier in the upstream system.")
    raw: Optional[dict] = Field(
        default=None,
        description="Optional copy of the original provider payload for debugging.",
    )


class Customer(_Base):
    """A customer / contact / counterparty."""

    name: str
    email: Optional[str] = None
    phone: Optional[str] = None
    is_active: bool = True
    currency: Optional[str] = None
    balance: Optional[Decimal] = None


class ChartOfAccounts(_Base):
    """A single general-ledger account."""

    name: str
    account_type: AccountType = AccountType.OTHER
    account_subtype: Optional[str] = None
    code: Optional[str] = None
    currency: Optional[str] = None
    is_active: bool = True


class LineItem(BaseModel):
    """A single line on an invoice or bill."""

    model_config = ConfigDict(extra="forbid")

    description: Optional[str] = None
    quantity: Optional[Decimal] = None
    unit_amount: Optional[Decimal] = None
    amount: Decimal = Decimal("0")
    account_source_id: Optional[str] = None
    tax_amount: Optional[Decimal] = None


class Invoice(_Base):
    """Accounts-receivable invoice (money owed to the org)."""

    customer_source_id: Optional[str] = None
    number: Optional[str] = None
    status: DocumentStatus = DocumentStatus.UNKNOWN
    currency: Optional[str] = None
    issue_date: Optional[date] = None
    due_date: Optional[date] = None
    total: Decimal = Decimal("0")
    balance: Optional[Decimal] = None
    line_items: List[LineItem] = Field(default_factory=list)


class Bill(_Base):
    """Accounts-payable bill (money the org owes a vendor)."""

    vendor_source_id: Optional[str] = None
    number: Optional[str] = None
    status: DocumentStatus = DocumentStatus.UNKNOWN
    currency: Optional[str] = None
    issue_date: Optional[date] = None
    due_date: Optional[date] = None
    total: Decimal = Decimal("0")
    balance: Optional[Decimal] = None
    line_items: List[LineItem] = Field(default_factory=list)


class JournalLine(BaseModel):
    """One debit or credit line within a journal entry."""

    model_config = ConfigDict(extra="forbid")

    account_source_id: Optional[str] = None
    description: Optional[str] = None
    debit: Decimal = Decimal("0")
    credit: Decimal = Decimal("0")


class JournalEntry(_Base):
    """A manual/general journal entry."""

    entry_date: Optional[date] = None
    memo: Optional[str] = None
    currency: Optional[str] = None
    lines: List[JournalLine] = Field(default_factory=list)

    @property
    def is_balanced(self) -> bool:
        """True when total debits equal total credits."""
        debits = sum((ln.debit for ln in self.lines), Decimal("0"))
        credits = sum((ln.credit for ln in self.lines), Decimal("0"))
        return debits == credits


class Transaction(_Base):
    """A bank / financial-account transaction (e.g. from Plaid)."""

    account_source_id: Optional[str] = None
    posted_at: Optional[datetime] = None
    amount: Decimal = Decimal("0")
    currency: Optional[str] = None
    description: Optional[str] = None
    merchant_name: Optional[str] = None
    pending: bool = False
    category: Optional[str] = None


__all__ = [
    "Provider",
    "AccountType",
    "DocumentStatus",
    "Customer",
    "ChartOfAccounts",
    "LineItem",
    "Invoice",
    "Bill",
    "JournalLine",
    "JournalEntry",
    "Transaction",
]
