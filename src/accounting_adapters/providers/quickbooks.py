"""QuickBooks Online adapter.

Maps QuickBooks Online (QBO) Query API responses onto the normalized model.
Auth is a standard OAuth2 bearer access token (the caller is responsible for
the OAuth dance and token refresh). QBO paginates its SQL-like Query API via
``STARTPOSITION`` / ``MAXRESULTS``.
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
    LineItem,
    Provider,
)
from ..transport import HttpTransport
from .base import BaseAdapter

QBO_BASE = "https://quickbooks.api.intuit.com/v3/company"

# QBO AccountType strings → normalized AccountType.
_QBO_ACCOUNT_TYPE = {
    "Bank": AccountType.ASSET,
    "Other Current Asset": AccountType.ASSET,
    "Fixed Asset": AccountType.ASSET,
    "Other Asset": AccountType.ASSET,
    "Accounts Receivable": AccountType.ASSET,
    "Accounts Payable": AccountType.LIABILITY,
    "Credit Card": AccountType.LIABILITY,
    "Long Term Liability": AccountType.LIABILITY,
    "Other Current Liability": AccountType.LIABILITY,
    "Equity": AccountType.EQUITY,
    "Income": AccountType.INCOME,
    "Other Income": AccountType.INCOME,
    "Expense": AccountType.EXPENSE,
    "Other Expense": AccountType.EXPENSE,
    "Cost of Goods Sold": AccountType.EXPENSE,
}


def _dec(value: Any) -> Decimal:
    if value is None:
        return Decimal("0")
    return Decimal(str(value))


def _opt_dec(value: Any) -> Optional[Decimal]:
    return None if value is None else Decimal(str(value))


def _invoice_status(payload: Dict[str, Any]) -> DocumentStatus:
    balance = _dec(payload.get("Balance"))
    total = _dec(payload.get("TotalAmt"))
    if total == 0:
        return DocumentStatus.UNKNOWN
    if balance == 0:
        return DocumentStatus.PAID
    if balance < total:
        return DocumentStatus.PARTIALLY_PAID
    return DocumentStatus.OPEN


class QuickBooksAdapter(BaseAdapter):
    """Read normalized records from QuickBooks Online."""

    provider = Provider.QUICKBOOKS

    def __init__(
        self,
        realm_id: str,
        access_token: str,
        *,
        base_url: str = QBO_BASE,
        page_size: int = 100,
        transport: Optional[HttpTransport] = None,
    ) -> None:
        self.realm_id = realm_id
        self.page_size = page_size
        transport = transport or HttpTransport(
            f"{base_url}/{realm_id}",
            token=access_token,
            default_headers={"Content-Type": "application/text"},
        )
        super().__init__(transport)

    # -- query plumbing -------------------------------------------------------

    def _query(self, entity: str) -> Iterator[Dict[str, Any]]:
        """Run a paginated QBO ``SELECT * FROM <entity>`` query."""
        start = 1
        while True:
            query = (
                f"SELECT * FROM {entity} "
                f"STARTPOSITION {start} MAXRESULTS {self.page_size}"
            )
            payload = self.transport.get("/query", params={"query": query})
            response = (payload or {}).get("QueryResponse", {}) or {}
            rows = response.get(entity, []) or []
            for row in rows:
                yield row
            if len(rows) < self.page_size:
                return
            start += self.page_size

    # -- mappers --------------------------------------------------------------

    def _map_customer(self, row: Dict[str, Any]) -> Customer:
        email = (row.get("PrimaryEmailAddr") or {}).get("Address")
        phone = (row.get("PrimaryPhone") or {}).get("FreeFormNumber")
        return Customer(
            provider=self.provider,
            source_id=str(row["Id"]),
            name=row.get("DisplayName") or row.get("CompanyName") or "",
            email=email,
            phone=phone,
            is_active=bool(row.get("Active", True)),
            currency=(row.get("CurrencyRef") or {}).get("value"),
            balance=_opt_dec(row.get("Balance")),
            raw=row,
        )

    def _map_account(self, row: Dict[str, Any]) -> ChartOfAccounts:
        qbo_type = row.get("AccountType", "")
        return ChartOfAccounts(
            provider=self.provider,
            source_id=str(row["Id"]),
            name=row.get("Name", ""),
            account_type=_QBO_ACCOUNT_TYPE.get(qbo_type, AccountType.OTHER),
            account_subtype=row.get("AccountSubType"),
            code=row.get("AcctNum"),
            currency=(row.get("CurrencyRef") or {}).get("value"),
            is_active=bool(row.get("Active", True)),
            raw=row,
        )

    def _map_invoice_lines(self, row: Dict[str, Any]) -> list:
        lines = []
        for line in row.get("Line", []) or []:
            if line.get("DetailType") != "SalesItemLineDetail":
                continue
            detail = line.get("SalesItemLineDetail", {}) or {}
            account_ref = detail.get("ItemAccountRef") or {}
            lines.append(
                LineItem(
                    description=line.get("Description"),
                    quantity=_opt_dec(detail.get("Qty")),
                    unit_amount=_opt_dec(detail.get("UnitPrice")),
                    amount=_dec(line.get("Amount")),
                    account_source_id=account_ref.get("value"),
                )
            )
        return lines

    def _map_invoice(self, row: Dict[str, Any]) -> Invoice:
        customer_ref = row.get("CustomerRef") or {}
        return Invoice(
            provider=self.provider,
            source_id=str(row["Id"]),
            customer_source_id=customer_ref.get("value"),
            number=row.get("DocNumber"),
            status=_invoice_status(row),
            currency=(row.get("CurrencyRef") or {}).get("value"),
            issue_date=row.get("TxnDate"),
            due_date=row.get("DueDate"),
            total=_dec(row.get("TotalAmt")),
            balance=_opt_dec(row.get("Balance")),
            line_items=self._map_invoice_lines(row),
            raw=row,
        )

    def _map_bill(self, row: Dict[str, Any]) -> Bill:
        vendor_ref = row.get("VendorRef") or {}
        lines = []
        for line in row.get("Line", []) or []:
            detail = line.get("AccountBasedExpenseLineDetail", {}) or {}
            account_ref = detail.get("AccountRef") or {}
            lines.append(
                LineItem(
                    description=line.get("Description"),
                    amount=_dec(line.get("Amount")),
                    account_source_id=account_ref.get("value"),
                )
            )
        balance = _dec(row.get("Balance"))
        total = _dec(row.get("TotalAmt"))
        status = DocumentStatus.PAID if balance == 0 and total > 0 else DocumentStatus.OPEN
        return Bill(
            provider=self.provider,
            source_id=str(row["Id"]),
            vendor_source_id=vendor_ref.get("value"),
            number=row.get("DocNumber"),
            status=status,
            currency=(row.get("CurrencyRef") or {}).get("value"),
            issue_date=row.get("TxnDate"),
            due_date=row.get("DueDate"),
            total=total,
            balance=balance,
            line_items=lines,
            raw=row,
        )

    # -- public read API ------------------------------------------------------

    def list_customers(self) -> Iterator[Customer]:
        for row in self._query("Customer"):
            yield self._map_customer(row)

    def list_accounts(self) -> Iterator[ChartOfAccounts]:
        for row in self._query("Account"):
            yield self._map_account(row)

    def list_invoices(self) -> Iterator[Invoice]:
        for row in self._query("Invoice"):
            yield self._map_invoice(row)

    def list_bills(self) -> Iterator[Bill]:
        for row in self._query("Bill"):
            yield self._map_bill(row)


__all__ = ["QuickBooksAdapter"]
