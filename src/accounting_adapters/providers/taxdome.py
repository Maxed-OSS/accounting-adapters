"""TaxDome adapter.

Maps the TaxDome public API onto the normalized model. TaxDome is a practice-
management platform; the surface that maps cleanly onto the normalized schema
is contacts/accounts (-> Customer) and invoices (-> Invoice). Auth is a
bearer access token; list endpoints paginate via ``page`` / ``per_page`` and
report total pages in the response metadata.
"""

from __future__ import annotations

from decimal import Decimal
from typing import Any, Dict, Iterator, Optional

from ..models import (
    Customer,
    DocumentStatus,
    Invoice,
    LineItem,
    Provider,
)
from ..transport import HttpTransport
from .base import BaseAdapter

TAXDOME_BASE = "https://api.taxdome.com/v1"

_TAXDOME_INVOICE_STATUS = {
    "draft": DocumentStatus.DRAFT,
    "open": DocumentStatus.OPEN,
    "sent": DocumentStatus.OPEN,
    "partial": DocumentStatus.PARTIALLY_PAID,
    "paid": DocumentStatus.PAID,
    "void": DocumentStatus.VOID,
    "overdue": DocumentStatus.OVERDUE,
}


def _dec(value: Any) -> Decimal:
    return Decimal("0") if value is None else Decimal(str(value))


def _opt_dec(value: Any) -> Optional[Decimal]:
    return None if value is None else Decimal(str(value))


class TaxDomeAdapter(BaseAdapter):
    """Read normalized contacts and invoices from TaxDome."""

    provider = Provider.TAXDOME

    def __init__(
        self,
        access_token: str,
        *,
        base_url: str = TAXDOME_BASE,
        page_size: int = 50,
        transport: Optional[HttpTransport] = None,
    ) -> None:
        self.page_size = page_size
        transport = transport or HttpTransport(base_url, token=access_token)
        super().__init__(transport)

    # -- pagination -----------------------------------------------------------

    def _paged(self, path: str) -> Iterator[Dict[str, Any]]:
        page = 1
        while True:
            payload = self.transport.get(
                path, params={"page": page, "per_page": self.page_size}
            )
            payload = payload or {}
            rows = payload.get("data", []) or []
            for row in rows:
                yield row
            meta = payload.get("meta", {}) or {}
            total_pages = meta.get("total_pages")
            if total_pages is not None:
                if page >= int(total_pages):
                    return
            elif len(rows) < self.page_size:
                return
            page += 1

    # -- mappers --------------------------------------------------------------

    def _map_account(self, row: Dict[str, Any]) -> Customer:
        return Customer(
            provider=self.provider,
            source_id=str(row["id"]),
            name=row.get("name") or row.get("display_name") or "",
            email=row.get("email"),
            phone=row.get("phone"),
            is_active=bool(row.get("active", True)),
            balance=_opt_dec(row.get("balance")),
            raw=row,
        )

    def _map_invoice(self, row: Dict[str, Any]) -> Invoice:
        lines = []
        for line in row.get("line_items", []) or []:
            lines.append(
                LineItem(
                    description=line.get("description"),
                    quantity=_opt_dec(line.get("quantity")),
                    unit_amount=_opt_dec(line.get("rate")),
                    amount=_dec(line.get("amount")),
                )
            )
        status = _TAXDOME_INVOICE_STATUS.get(
            (row.get("status") or "").lower(), DocumentStatus.UNKNOWN
        )
        return Invoice(
            provider=self.provider,
            source_id=str(row["id"]),
            customer_source_id=(
                str(row["account_id"]) if row.get("account_id") else None
            ),
            number=row.get("number"),
            status=status,
            currency=row.get("currency"),
            issue_date=row.get("issued_at"),
            due_date=row.get("due_at"),
            total=_dec(row.get("total")),
            balance=_opt_dec(row.get("balance_due")),
            line_items=lines,
            raw=row,
        )

    # -- public read API ------------------------------------------------------

    def list_customers(self) -> Iterator[Customer]:
        for row in self._paged("/accounts"):
            yield self._map_account(row)

    def list_invoices(self) -> Iterator[Invoice]:
        for row in self._paged("/invoices"):
            yield self._map_invoice(row)


__all__ = ["TaxDomeAdapter"]
