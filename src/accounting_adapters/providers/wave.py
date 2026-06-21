"""Wave adapter.

Maps Wave's GraphQL Business API onto the normalized model. Wave is unusual
among the supported providers in that it exposes a single GraphQL endpoint
(``/graphql/public``) rather than REST resources, so this adapter POSTs a query
with ``edges`` / ``pageInfo`` cursor pagination instead of using the REST page
helper.

Auth is an OAuth2 bearer access token. Every accounting object is scoped to a
``businessId``. Wave money is an ``{"value": "...", "currency": {"code": ...}}``
object, which the mappers unwrap.
"""

from __future__ import annotations

from decimal import Decimal
from typing import Any, Dict, Iterator, List, Optional

from ..models import (
    Customer,
    DocumentStatus,
    Invoice,
    LineItem,
    Provider,
)
from ..transport import HttpTransport
from .base import BaseAdapter

WAVE_BASE = "https://gql.waveapps.com"
WAVE_GRAPHQL_PATH = "/graphql/public"

# Wave invoice status enum → normalized status.
_WAVE_INVOICE_STATUS = {
    "DRAFT": DocumentStatus.DRAFT,
    "SAVED": DocumentStatus.OPEN,
    "SENT": DocumentStatus.OPEN,
    "VIEWED": DocumentStatus.OPEN,
    "PARTIAL": DocumentStatus.PARTIALLY_PAID,
    "PAID": DocumentStatus.PAID,
    "OVERDUE": DocumentStatus.OVERDUE,
}

_CUSTOMERS_QUERY = """
query Customers($businessId: ID!, $page: Int!, $pageSize: Int!) {
  business(id: $businessId) {
    customers(page: $page, pageSize: $pageSize) {
      pageInfo { currentPage totalPages }
      edges { node {
        id name email phone currency { code }
        outstanding { amount: value }
      } }
    }
  }
}
"""

_INVOICES_QUERY = """
query Invoices($businessId: ID!, $page: Int!, $pageSize: Int!) {
  business(id: $businessId) {
    invoices(page: $page, pageSize: $pageSize) {
      pageInfo { currentPage totalPages }
      edges { node {
        id invoiceNumber status invoiceDate dueDate
        customer { id }
        currency { code }
        total { value }
        amountDue { value }
        items { description quantity unitPrice { value } total { value } }
      } }
    }
  }
}
"""


def _dec(value: Any) -> Decimal:
    return Decimal("0") if value is None else Decimal(str(value))


def _opt_dec(value: Any) -> Optional[Decimal]:
    return None if value is None else Decimal(str(value))


def _money(value: Any) -> Optional[Decimal]:
    """Unwrap a Wave money node (``{"value": "..."}`` or ``{"amount": ...}``)."""
    if value is None:
        return None
    if isinstance(value, dict):
        return _opt_dec(value.get("value", value.get("amount")))
    return _opt_dec(value)


def _currency_code(node: Dict[str, Any]) -> Optional[str]:
    currency = node.get("currency") or {}
    if isinstance(currency, dict):
        return currency.get("code")
    return None


class WaveAdapter(BaseAdapter):
    """Read normalized customers and invoices from Wave (GraphQL)."""

    provider = Provider.WAVE

    def __init__(
        self,
        business_id: str,
        access_token: str,
        *,
        base_url: str = WAVE_BASE,
        page_size: int = 50,
        transport: Optional[HttpTransport] = None,
    ) -> None:
        self.business_id = business_id
        self.page_size = page_size
        transport = transport or HttpTransport(
            base_url,
            token=access_token,
            default_headers={"Content-Type": "application/json"},
        )
        super().__init__(transport)

    # -- GraphQL plumbing -----------------------------------------------------

    def _query(self, query: str, root_field: str) -> Iterator[Dict[str, Any]]:
        """Run a paginated Wave GraphQL query and yield each connection node."""
        page = 1
        while True:
            payload = self.transport.post(
                WAVE_GRAPHQL_PATH,
                json={
                    "query": query,
                    "variables": {
                        "businessId": self.business_id,
                        "page": page,
                        "pageSize": self.page_size,
                    },
                },
            )
            business = (((payload or {}).get("data") or {}).get("business")) or {}
            connection = business.get(root_field) or {}
            edges = connection.get("edges", []) or []
            for edge in edges:
                node = (edge or {}).get("node")
                if node:
                    yield node
            page_info = connection.get("pageInfo") or {}
            current = page_info.get("currentPage")
            total = page_info.get("totalPages")
            if total is not None and current is not None:
                if int(current) >= int(total):
                    return
            elif len(edges) < self.page_size:
                return
            page += 1

    # -- mappers --------------------------------------------------------------

    def _map_customer(self, node: Dict[str, Any]) -> Customer:
        return Customer(
            provider=self.provider,
            source_id=str(node["id"]),
            name=node.get("name", ""),
            email=node.get("email"),
            phone=node.get("phone"),
            currency=_currency_code(node),
            balance=_money(node.get("outstanding")),
            raw=node,
        )

    def _map_lines(self, node: Dict[str, Any]) -> List[LineItem]:
        lines = []
        for item in node.get("items", []) or []:
            lines.append(
                LineItem(
                    description=item.get("description"),
                    quantity=_opt_dec(item.get("quantity")),
                    unit_amount=_money(item.get("unitPrice")),
                    amount=_dec(_money(item.get("total"))),
                )
            )
        return lines

    def _map_invoice(self, node: Dict[str, Any]) -> Invoice:
        customer = node.get("customer") or {}
        status = _WAVE_INVOICE_STATUS.get(
            (node.get("status") or "").upper(), DocumentStatus.UNKNOWN
        )
        return Invoice(
            provider=self.provider,
            source_id=str(node["id"]),
            customer_source_id=str(customer["id"]) if customer.get("id") else None,
            number=node.get("invoiceNumber"),
            status=status,
            currency=_currency_code(node),
            issue_date=node.get("invoiceDate"),
            due_date=node.get("dueDate"),
            total=_dec(_money(node.get("total"))),
            balance=_money(node.get("amountDue")),
            line_items=self._map_lines(node),
            raw=node,
        )

    # -- public read API ------------------------------------------------------

    def list_customers(self) -> Iterator[Customer]:
        for node in self._query(_CUSTOMERS_QUERY, "customers"):
            yield self._map_customer(node)

    def list_invoices(self) -> Iterator[Invoice]:
        for node in self._query(_INVOICES_QUERY, "invoices"):
            yield self._map_invoice(node)


__all__ = ["WaveAdapter"]
