"""Plaid adapter.

Maps Plaid's ``/transactions/get`` response onto the normalized
:class:`~accounting_adapters.models.Transaction`. Plaid auth is a
``client_id`` + ``secret`` pair posted in the request body together with an
``access_token`` representing a linked Item. Pagination is offset-based via
``options.offset`` against the reported ``total_transactions``.

Plaid signs its amounts as positive for outflow; we preserve Plaid's raw
sign in the normalized ``amount`` and keep the original payload in ``raw``.
"""

from __future__ import annotations

from datetime import datetime, timezone
from decimal import Decimal
from typing import Any, Dict, Iterator, Optional

from ..models import Provider, Transaction
from ..transport import HttpTransport
from .base import BaseAdapter

PLAID_ENVIRONMENTS = {
    "sandbox": "https://sandbox.plaid.com",
    "development": "https://development.plaid.com",
    "production": "https://production.plaid.com",
}


def _dec(value: Any) -> Decimal:
    return Decimal("0") if value is None else Decimal(str(value))


def _parse_posted(value: Optional[str]) -> Optional[datetime]:
    if not value:
        return None
    try:
        # Plaid ``date`` is YYYY-MM-DD; ``datetime`` (authorized_datetime) is ISO.
        if "T" in value:
            return datetime.fromisoformat(value.replace("Z", "+00:00"))
        return datetime.fromisoformat(value)
    except ValueError:
        return None


class PlaidAdapter(BaseAdapter):
    """Read normalized bank transactions from Plaid."""

    provider = Provider.PLAID

    def __init__(
        self,
        client_id: str,
        secret: str,
        access_token: str,
        *,
        environment: str = "sandbox",
        base_url: Optional[str] = None,
        page_size: int = 100,
        transport: Optional[HttpTransport] = None,
    ) -> None:
        self.client_id = client_id
        self.secret = secret
        self.access_token = access_token
        self.page_size = page_size
        resolved_base = base_url or PLAID_ENVIRONMENTS.get(
            environment, PLAID_ENVIRONMENTS["sandbox"]
        )
        transport = transport or HttpTransport(
            resolved_base,
            default_headers={"Content-Type": "application/json"},
        )
        super().__init__(transport)

    def _body(self, **extra: Any) -> Dict[str, Any]:
        body = {
            "client_id": self.client_id,
            "secret": self.secret,
            "access_token": self.access_token,
        }
        body.update(extra)
        return body

    def _map_transaction(self, row: Dict[str, Any]) -> Transaction:
        return Transaction(
            provider=self.provider,
            source_id=str(row["transaction_id"]),
            account_source_id=row.get("account_id"),
            posted_at=_parse_posted(row.get("authorized_datetime") or row.get("date")),
            amount=_dec(row.get("amount")),
            currency=row.get("iso_currency_code") or row.get("unofficial_currency_code"),
            description=row.get("name"),
            merchant_name=row.get("merchant_name"),
            pending=bool(row.get("pending", False)),
            category=_primary_category(row),
            raw=row,
        )

    def list_transactions(
        self,
        *,
        start_date: str = "1970-01-01",
        end_date: Optional[str] = None,
    ) -> Iterator[Transaction]:
        """Yield transactions between ``start_date`` and ``end_date`` (ISO dates)."""
        end_date = end_date or datetime.now(timezone.utc).date().isoformat()
        offset = 0
        total: Optional[int] = None
        while True:
            payload = self.transport.post(
                "/transactions/get",
                json=self._body(
                    start_date=start_date,
                    end_date=end_date,
                    options={"count": self.page_size, "offset": offset},
                ),
            )
            payload = payload or {}
            rows = payload.get("transactions", []) or []
            for row in rows:
                yield self._map_transaction(row)
            if total is None:
                total = payload.get("total_transactions", len(rows))
            offset += len(rows)
            if not rows or offset >= (total or 0):
                return


def _primary_category(row: Dict[str, Any]) -> Optional[str]:
    # Plaid's newer "personal_finance_category" is preferred; fall back to the
    # legacy hierarchical "category" list.
    pfc = row.get("personal_finance_category")
    if isinstance(pfc, dict) and pfc.get("primary"):
        return pfc["primary"]
    legacy = row.get("category")
    if isinstance(legacy, list) and legacy:
        return legacy[0]
    return None


__all__ = ["PlaidAdapter"]
