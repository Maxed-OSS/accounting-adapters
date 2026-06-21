"""FreshBooks adapter.

Maps the FreshBooks Accounting API onto the normalized model. Auth is an
OAuth2 bearer access token; every accounting call is scoped to a business's
``account_id`` and lives under ``/accounting/account/{account_id}/...``.
FreshBooks paginates list endpoints via a 1-based ``page`` query parameter and
reports ``pages`` in each response's ``meta`` block.

FreshBooks money is expressed as an ``{"amount": "...", "code": "USD"}`` object
rather than a bare scalar, so the mappers unwrap that shape.
"""

from __future__ import annotations

from decimal import Decimal
from typing import Any, Dict, Iterator, Optional

from ..models import (
    Bill,
    Customer,
    DocumentStatus,
    Invoice,
    LineItem,
    Provider,
)
from ..transport import HttpTransport
from .base import BaseAdapter

FRESHBOOKS_BASE = "https://api.freshbooks.com/accounting/account"

# FreshBooks invoice status integers (v3 "status" field) → normalized status.
_FRESHBOOKS_INVOICE_STATUS = {
    1: DocumentStatus.DRAFT,
    2: DocumentStatus.OPEN,        # sent
    3: DocumentStatus.OPEN,        # viewed
    4: DocumentStatus.PAID,
    5: DocumentStatus.OPEN,        # auto-paid pending
    6: DocumentStatus.OVERDUE,
    7: DocumentStatus.OVERDUE,     # retry
    8: DocumentStatus.VOID,        # declined
    9: DocumentStatus.PARTIALLY_PAID,
}

# FreshBooks also exposes a textual ``v3_status`` which is more reliable.
_FRESHBOOKS_V3_STATUS = {
    "draft": DocumentStatus.DRAFT,
    "created": DocumentStatus.OPEN,
    "sent": DocumentStatus.OPEN,
    "viewed": DocumentStatus.OPEN,
    "partial": DocumentStatus.PARTIALLY_PAID,
    "paid": DocumentStatus.PAID,
    "overdue": DocumentStatus.OVERDUE,
    "disputed": DocumentStatus.OPEN,
    "resolved": DocumentStatus.PAID,
}


def _dec(value: Any) -> Decimal:
    return Decimal("0") if value is None else Decimal(str(value))


def _opt_dec(value: Any) -> Optional[Decimal]:
    return None if value is None else Decimal(str(value))


def _money(value: Any) -> Optional[Decimal]:
    """Unwrap a FreshBooks ``{"amount": "...", "code": "USD"}`` money object."""
    if value is None:
        return None
    if isinstance(value, dict):
        return _opt_dec(value.get("amount"))
    return _opt_dec(value)


def _money_code(value: Any) -> Optional[str]:
    if isinstance(value, dict):
        return value.get("code")
    return None


class FreshBooksAdapter(BaseAdapter):
    """Read normalized clients and invoices from FreshBooks."""

    provider = Provider.FRESHBOOKS

    def __init__(
        self,
        account_id: str,
        access_token: str,
        *,
        base_url: str = FRESHBOOKS_BASE,
        page_size: int = 100,
        transport: Optional[HttpTransport] = None,
    ) -> None:
        self.account_id = account_id
        self.page_size = page_size
        transport = transport or HttpTransport(
            f"{base_url}/{account_id}",
            token=access_token,
            default_headers={"Content-Type": "application/json"},
        )
        super().__init__(transport)

    # -- pagination -----------------------------------------------------------

    def _paged(self, path: str, collection: str) -> Iterator[Dict[str, Any]]:
        """Iterate a FreshBooks ``response.result.{collection}`` list."""
        page = 1
        while True:
            payload = self.transport.get(
                path, params={"page": page, "per_page": self.page_size}
            )
            result = (((payload or {}).get("response") or {}).get("result")) or {}
            rows = result.get(collection, []) or []
            for row in rows:
                yield row
            pages = result.get("pages")
            if pages is not None:
                if page >= int(pages):
                    return
            elif len(rows) < self.page_size:
                return
            page += 1

    # -- mappers --------------------------------------------------------------

    def _map_client(self, row: Dict[str, Any]) -> Customer:
        first = row.get("fname") or ""
        last = row.get("lname") or ""
        person = f"{first} {last}".strip()
        name = row.get("organization") or person or row.get("email") or ""
        return Customer(
            provider=self.provider,
            source_id=str(row["id"]),
            name=name,
            email=row.get("email"),
            phone=row.get("home_phone") or row.get("bus_phone") or row.get("mob_phone"),
            is_active=(int(row.get("vis_state", 0)) == 0),  # 0 = active, 1 = deleted
            currency=row.get("currency_code"),
            balance=_money(row.get("outstanding_balance")),
            raw=row,
        )

    def _invoice_status(self, row: Dict[str, Any]) -> DocumentStatus:
        v3 = (row.get("v3_status") or "").lower()
        if v3 in _FRESHBOOKS_V3_STATUS:
            return _FRESHBOOKS_V3_STATUS[v3]
        try:
            return _FRESHBOOKS_INVOICE_STATUS.get(
                int(row.get("status")), DocumentStatus.UNKNOWN
            )
        except (TypeError, ValueError):
            return DocumentStatus.UNKNOWN

    def _map_lines(self, row: Dict[str, Any]) -> list:
        lines = []
        for line in row.get("lines", []) or []:
            lines.append(
                LineItem(
                    description=line.get("name") or line.get("description"),
                    quantity=_opt_dec(line.get("qty")),
                    unit_amount=_money(line.get("unit_cost")),
                    amount=_dec(_money(line.get("amount"))),
                    tax_amount=_opt_dec(line.get("tax_amount1")),
                )
            )
        return lines

    def _map_invoice(self, row: Dict[str, Any]) -> Invoice:
        return Invoice(
            provider=self.provider,
            source_id=str(row["id"]),
            customer_source_id=(
                str(row["customerid"]) if row.get("customerid") is not None else None
            ),
            number=row.get("invoice_number"),
            status=self._invoice_status(row),
            currency=row.get("currency_code") or _money_code(row.get("amount")),
            issue_date=row.get("create_date"),
            due_date=row.get("due_date"),
            total=_dec(_money(row.get("amount"))),
            balance=_money(row.get("outstanding")),
            line_items=self._map_lines(row),
            raw=row,
        )

    # -- public read API ------------------------------------------------------

    def list_customers(self) -> Iterator[Customer]:
        for row in self._paged("/users/clients", "clients"):
            yield self._map_client(row)

    def list_invoices(self) -> Iterator[Invoice]:
        for row in self._paged("/invoices/invoices", "invoices"):
            yield self._map_invoice(row)

    def list_bills(self) -> Iterator[Bill]:
        """FreshBooks "bills" (vendor payables) live under ``/bills/bills``."""
        for row in self._paged("/bills/bills", "bills"):
            yield self._map_bill(row)

    def _map_bill(self, row: Dict[str, Any]) -> Bill:
        lines = []
        for line in row.get("lines", []) or []:
            lines.append(
                LineItem(
                    description=line.get("description") or line.get("name"),
                    quantity=_opt_dec(line.get("quantity")),
                    unit_amount=_money(line.get("unit_cost")),
                    amount=_dec(_money(line.get("total_amount") or line.get("amount"))),
                )
            )
        outstanding = _money(row.get("outstanding"))
        total = _dec(_money(row.get("amount")))
        if outstanding is not None and outstanding == 0 and total > 0:
            status = DocumentStatus.PAID
        elif outstanding is not None and total > 0 and 0 < outstanding < total:
            status = DocumentStatus.PARTIALLY_PAID
        else:
            status = DocumentStatus.OPEN
        return Bill(
            provider=self.provider,
            source_id=str(row["id"]),
            vendor_source_id=(
                str(row["vendorid"]) if row.get("vendorid") is not None else None
            ),
            number=row.get("bill_number"),
            status=status,
            currency=row.get("currency_code") or _money_code(row.get("amount")),
            issue_date=row.get("issue_date"),
            due_date=row.get("due_date"),
            total=total,
            balance=outstanding,
            line_items=lines,
            raw=row,
        )


__all__ = ["FreshBooksAdapter"]
