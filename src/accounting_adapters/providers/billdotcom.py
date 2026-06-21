"""Bill.com adapter.

Maps the Bill.com v3 API onto the normalized model, focused on the
accounts-payable surface (vendors and bills). Bill.com auth is a session
``devKey`` + session token passed as headers; list endpoints paginate via a
``max`` page size and a ``start`` offset.
"""

from __future__ import annotations

from decimal import Decimal
from typing import Any, Dict, Iterator, Optional

from ..models import (
    Bill,
    Customer,
    DocumentStatus,
    LineItem,
    Provider,
)
from ..transport import HttpTransport
from .base import BaseAdapter

BILLDOTCOM_BASE = "https://gateway.prod.bill.com/connect/v3"

# Bill.com payment status codes → normalized status.
_BILL_PAYMENT_STATUS = {
    "PAID_IN_FULL": DocumentStatus.PAID,
    "PARTIAL_PAYMENT": DocumentStatus.PARTIALLY_PAID,
    "OPEN": DocumentStatus.OPEN,
    "SCHEDULED": DocumentStatus.OPEN,
}


def _dec(value: Any) -> Decimal:
    return Decimal("0") if value is None else Decimal(str(value))


def _opt_dec(value: Any) -> Optional[Decimal]:
    return None if value is None else Decimal(str(value))


class BillDotComAdapter(BaseAdapter):
    """Read normalized vendors and bills from Bill.com."""

    provider = Provider.BILLDOTCOM

    def __init__(
        self,
        dev_key: str,
        session_id: str,
        *,
        base_url: str = BILLDOTCOM_BASE,
        page_size: int = 100,
        transport: Optional[HttpTransport] = None,
    ) -> None:
        self.page_size = page_size
        transport = transport or HttpTransport(
            base_url,
            default_headers={
                "devKey": dev_key,
                "sessionId": session_id,
            },
        )
        super().__init__(transport)

    # -- pagination -----------------------------------------------------------

    def _paged(self, path: str) -> Iterator[Dict[str, Any]]:
        start = 0
        while True:
            payload = self.transport.get(
                path, params={"max": self.page_size, "start": start}
            )
            rows = (payload or {}).get("results", []) or []
            for row in rows:
                yield row
            if len(rows) < self.page_size:
                return
            start += self.page_size

    # -- mappers --------------------------------------------------------------

    def _map_vendor(self, row: Dict[str, Any]) -> Customer:
        return Customer(
            provider=self.provider,
            source_id=str(row["id"]),
            name=row.get("name", ""),
            email=row.get("email"),
            phone=row.get("phone"),
            is_active=(row.get("isActive", "1") in ("1", 1, True, "ACTIVE")),
            balance=_opt_dec(row.get("balance")),
            raw=row,
        )

    def _map_bill(self, row: Dict[str, Any]) -> Bill:
        lines = []
        for line in row.get("billLineItems", []) or []:
            lines.append(
                LineItem(
                    description=line.get("description"),
                    amount=_dec(line.get("amount")),
                    account_source_id=line.get("chartOfAccountId"),
                )
            )
        status = _BILL_PAYMENT_STATUS.get(
            row.get("paymentStatus", ""), DocumentStatus.UNKNOWN
        )
        return Bill(
            provider=self.provider,
            source_id=str(row["id"]),
            vendor_source_id=str(row["vendorId"]) if row.get("vendorId") else None,
            number=row.get("invoiceNumber"),
            status=status,
            issue_date=row.get("invoiceDate"),
            due_date=row.get("dueDate"),
            total=_dec(row.get("amount")),
            balance=_opt_dec(row.get("openAmount")),
            line_items=lines,
            raw=row,
        )

    # -- public read API ------------------------------------------------------

    def list_customers(self) -> Iterator[Customer]:
        # In an AP context Bill.com "customers" are vendors.
        for row in self._paged("/vendors"):
            yield self._map_vendor(row)

    def list_vendors(self) -> Iterator[Customer]:
        return self.list_customers()

    def list_bills(self) -> Iterator[Bill]:
        for row in self._paged("/bills"):
            yield self._map_bill(row)


__all__ = ["BillDotComAdapter"]
