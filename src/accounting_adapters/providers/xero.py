"""Xero adapter.

Maps the Xero Accounting API onto the normalized model. Auth is an OAuth2
bearer access token plus a ``Xero-tenant-id`` header. Xero paginates list
endpoints via a 1-based ``page`` query parameter (100 records/page).
"""

from __future__ import annotations

from decimal import Decimal
from typing import Any, Dict, Iterator, Optional

from ..models import (
    AccountType,
    Bill,
    ChartOfAccounts,
    Customer,
    DocumentStatus,
    Invoice,
    JournalEntry,
    JournalLine,
    LineItem,
    Provider,
    Transaction,
)
from ..transport import HttpTransport
from .base import BaseAdapter

XERO_BASE = "https://api.xero.com/api.xro/2.0"

_XERO_ACCOUNT_CLASS = {
    "ASSET": AccountType.ASSET,
    "LIABILITY": AccountType.LIABILITY,
    "EQUITY": AccountType.EQUITY,
    "REVENUE": AccountType.INCOME,
    "EXPENSE": AccountType.EXPENSE,
}

_XERO_INVOICE_STATUS = {
    "DRAFT": DocumentStatus.DRAFT,
    "SUBMITTED": DocumentStatus.OPEN,
    "AUTHORISED": DocumentStatus.OPEN,
    "PAID": DocumentStatus.PAID,
    "VOIDED": DocumentStatus.VOID,
    "DELETED": DocumentStatus.VOID,
}


def _dec(value: Any) -> Decimal:
    return Decimal("0") if value is None else Decimal(str(value))


def _opt_dec(value: Any) -> Optional[Decimal]:
    return None if value is None else Decimal(str(value))


def _status_for(payload: Dict[str, Any]) -> DocumentStatus:
    raw_status = (payload.get("Status") or "").upper()
    base = _XERO_INVOICE_STATUS.get(raw_status, DocumentStatus.UNKNOWN)
    if base == DocumentStatus.OPEN:
        due = _dec(payload.get("AmountDue"))
        total = _dec(payload.get("Total"))
        if total > 0 and 0 < due < total:
            return DocumentStatus.PARTIALLY_PAID
    return base


class XeroAdapter(BaseAdapter):
    """Read normalized records from Xero."""

    provider = Provider.XERO

    def __init__(
        self,
        tenant_id: str,
        access_token: str,
        *,
        base_url: str = XERO_BASE,
        page_size: int = 100,
        transport: Optional[HttpTransport] = None,
    ) -> None:
        self.tenant_id = tenant_id
        self.page_size = page_size
        transport = transport or HttpTransport(
            base_url,
            token=access_token,
            default_headers={"Xero-tenant-id": tenant_id},
        )
        super().__init__(transport)

    # -- pagination -----------------------------------------------------------

    def _paged(self, path: str, items_key: str) -> Iterator[Dict[str, Any]]:
        page = 1
        while True:
            payload = self.transport.get(path, params={"page": page})
            rows = (payload or {}).get(items_key, []) or []
            for row in rows:
                yield row
            if len(rows) < self.page_size:
                return
            page += 1

    # -- mappers --------------------------------------------------------------

    def _map_contact(self, row: Dict[str, Any]) -> Customer:
        balances = row.get("Balances") or {}
        receivable = (balances.get("AccountsReceivable") or {}).get("Outstanding")
        return Customer(
            provider=self.provider,
            source_id=row["ContactID"],
            name=row.get("Name", ""),
            email=row.get("EmailAddress"),
            phone=_first_phone(row),
            is_active=(row.get("ContactStatus", "ACTIVE") == "ACTIVE"),
            currency=row.get("DefaultCurrency"),
            balance=_opt_dec(receivable),
            raw=row,
        )

    def _map_account(self, row: Dict[str, Any]) -> ChartOfAccounts:
        return ChartOfAccounts(
            provider=self.provider,
            source_id=row["AccountID"],
            name=row.get("Name", ""),
            account_type=_XERO_ACCOUNT_CLASS.get(
                (row.get("Class") or "").upper(), AccountType.OTHER
            ),
            account_subtype=row.get("Type"),
            code=row.get("Code"),
            currency=row.get("CurrencyCode"),
            is_active=(row.get("Status", "ACTIVE") == "ACTIVE"),
            raw=row,
        )

    def _map_line_items(self, row: Dict[str, Any]) -> list:
        items = []
        for line in row.get("LineItems", []) or []:
            items.append(
                LineItem(
                    description=line.get("Description"),
                    quantity=_opt_dec(line.get("Quantity")),
                    unit_amount=_opt_dec(line.get("UnitAmount")),
                    amount=_dec(line.get("LineAmount")),
                    account_source_id=line.get("AccountCode"),
                    tax_amount=_opt_dec(line.get("TaxAmount")),
                )
            )
        return items

    def _map_invoice(self, row: Dict[str, Any]) -> Invoice:
        contact = row.get("Contact") or {}
        return Invoice(
            provider=self.provider,
            source_id=row["InvoiceID"],
            customer_source_id=contact.get("ContactID"),
            number=row.get("InvoiceNumber"),
            status=_status_for(row),
            currency=row.get("CurrencyCode"),
            issue_date=_xero_date(row.get("DateString") or row.get("Date")),
            due_date=_xero_date(row.get("DueDateString") or row.get("DueDate")),
            total=_dec(row.get("Total")),
            balance=_opt_dec(row.get("AmountDue")),
            line_items=self._map_line_items(row),
            raw=row,
        )

    def _map_bill(self, row: Dict[str, Any]) -> Bill:
        contact = row.get("Contact") or {}
        return Bill(
            provider=self.provider,
            source_id=row["InvoiceID"],
            vendor_source_id=contact.get("ContactID"),
            number=row.get("InvoiceNumber"),
            status=_status_for(row),
            currency=row.get("CurrencyCode"),
            issue_date=_xero_date(row.get("DateString") or row.get("Date")),
            due_date=_xero_date(row.get("DueDateString") or row.get("DueDate")),
            total=_dec(row.get("Total")),
            balance=_opt_dec(row.get("AmountDue")),
            line_items=self._map_line_items(row),
            raw=row,
        )

    def _map_journal(self, row: Dict[str, Any]) -> JournalEntry:
        lines = []
        for jl in row.get("JournalLines", []) or []:
            net = _dec(jl.get("NetAmount"))
            debit = net if net >= 0 else Decimal("0")
            credit = -net if net < 0 else Decimal("0")
            lines.append(
                JournalLine(
                    account_source_id=jl.get("AccountCode"),
                    description=jl.get("Description"),
                    debit=debit,
                    credit=credit,
                )
            )
        return JournalEntry(
            provider=self.provider,
            source_id=row["JournalID"],
            entry_date=_xero_date(row.get("JournalDate")),
            memo=row.get("Reference"),
            lines=lines,
            raw=row,
        )

    def _map_bank_transaction(self, row: Dict[str, Any]) -> Transaction:
        contact = row.get("Contact") or {}
        bank_account = row.get("BankAccount") or {}
        # Xero reports ``Total`` as a positive magnitude and carries the
        # direction in ``Type`` (SPEND* = money out, RECEIVE* = money in). We
        # normalize to the library's existing sign convention (positive ==
        # outflow, as preserved by the Plaid adapter): SPEND is positive,
        # RECEIVE is negative.
        total = _dec(row.get("Total"))
        is_outflow = (row.get("Type") or "").upper().startswith("SPEND")
        amount = total if is_outflow else -total
        name = contact.get("Name")
        return Transaction(
            provider=self.provider,
            source_id=row["BankTransactionID"],
            account_source_id=bank_account.get("AccountID"),
            posted_at=_xero_date(row.get("DateString") or row.get("Date")),
            amount=amount,
            currency=row.get("CurrencyCode"),
            description=row.get("Reference") or name,
            merchant_name=name,
            raw=row,
        )

    # -- public read API ------------------------------------------------------

    def list_customers(self) -> Iterator[Customer]:
        for row in self._paged("/Contacts", "Contacts"):
            yield self._map_contact(row)

    def list_accounts(self) -> Iterator[ChartOfAccounts]:
        # The Accounts endpoint is not paginated; it returns the full chart.
        payload = self.transport.get("/Accounts")
        for row in (payload or {}).get("Accounts", []) or []:
            yield self._map_account(row)

    def list_invoices(self) -> Iterator[Invoice]:
        for row in self._paged("/Invoices", "Invoices"):
            if (row.get("Type") or "").upper() == "ACCREC":
                yield self._map_invoice(row)

    def list_bills(self) -> Iterator[Bill]:
        for row in self._paged("/Invoices", "Invoices"):
            if (row.get("Type") or "").upper() == "ACCPAY":
                yield self._map_bill(row)

    def list_journal_entries(self) -> Iterator[JournalEntry]:
        for row in self._paged("/Journals", "Journals"):
            yield self._map_journal(row)

    def list_transactions(self) -> Iterator[Transaction]:
        for row in self._paged("/BankTransactions", "BankTransactions"):
            yield self._map_bank_transaction(row)


def _first_phone(row: Dict[str, Any]) -> Optional[str]:
    for phone in row.get("Phones", []) or []:
        number = phone.get("PhoneNumber")
        if number:
            area = phone.get("PhoneAreaCode") or ""
            return f"{area}{number}".strip() or None
    return None


def _xero_date(value: Optional[str]) -> Optional[str]:
    """Return an ISO date string Pydantic can parse, or None.

    Xero often returns ``DateString`` as ISO already; ``/Date(...)/`` epoch
    forms are returned by some endpoints and are left for the caller's raw
    payload rather than guessed at here.
    """
    if not value:
        return None
    if value.startswith("/Date("):
        return None
    return value[:10]


__all__ = ["XeroAdapter"]
