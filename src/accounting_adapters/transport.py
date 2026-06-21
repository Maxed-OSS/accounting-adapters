"""HTTP transport layer shared by all provider adapters.

Provides:
  * a thin ``requests``-backed client with bearer-token plumbing,
  * automatic retry with exponential backoff + jitter on 429 / 5xx,
  * honoring of ``Retry-After`` headers,
  * a normalized exception surface,
  * a generic cursor/page-driven pagination helper.

This module reads from upstream public APIs only. It has no notion of any
destination ledger and performs no write-back beyond the explicit verb the
caller passes to :meth:`HttpTransport.request`.
"""

from __future__ import annotations

import random
import time
from typing import Any, Callable, Dict, Iterator, Mapping, Optional

import requests

from .exceptions import (
    ApiError,
    AuthError,
    NotFoundError,
    RateLimitError,
)


class HttpTransport:
    """A small, well-behaved HTTP client for upstream accounting APIs."""

    def __init__(
        self,
        base_url: str,
        *,
        token: Optional[str] = None,
        default_headers: Optional[Mapping[str, str]] = None,
        session: Optional[requests.Session] = None,
        max_retries: int = 4,
        backoff_base: float = 0.5,
        backoff_cap: float = 30.0,
        timeout: float = 30.0,
        sleep: Callable[[float], None] = time.sleep,
    ) -> None:
        self.base_url = base_url.rstrip("/")
        self.token = token
        self.default_headers: Dict[str, str] = dict(default_headers or {})
        self.session = session or requests.Session()
        self.max_retries = max_retries
        self.backoff_base = backoff_base
        self.backoff_cap = backoff_cap
        self.timeout = timeout
        self._sleep = sleep

    # -- header / url helpers -------------------------------------------------

    def _headers(self, extra: Optional[Mapping[str, str]] = None) -> Dict[str, str]:
        headers = {"Accept": "application/json"}
        headers.update(self.default_headers)
        if self.token:
            headers.setdefault("Authorization", f"Bearer {self.token}")
        if extra:
            headers.update(extra)
        return headers

    def _url(self, path: str) -> str:
        if path.startswith("http://") or path.startswith("https://"):
            return path
        return f"{self.base_url}/{path.lstrip('/')}"

    # -- backoff --------------------------------------------------------------

    def _backoff_seconds(self, attempt: int, retry_after: Optional[float]) -> float:
        if retry_after is not None:
            return min(retry_after, self.backoff_cap)
        # Exponential backoff with full jitter.
        ceiling = min(self.backoff_cap, self.backoff_base * (2 ** attempt))
        return random.uniform(0, ceiling)

    @staticmethod
    def _parse_retry_after(response: requests.Response) -> Optional[float]:
        value = response.headers.get("Retry-After")
        if value is None:
            return None
        try:
            return float(value)
        except (TypeError, ValueError):
            return None

    # -- core request ---------------------------------------------------------

    def request(
        self,
        method: str,
        path: str,
        *,
        params: Optional[Mapping[str, Any]] = None,
        json: Optional[Any] = None,
        data: Optional[Any] = None,
        headers: Optional[Mapping[str, str]] = None,
    ) -> Any:
        """Perform an HTTP request and return parsed JSON.

        Retries idempotently on 429 and 5xx up to ``max_retries`` times.
        Raises a typed :class:`~accounting_adapters.exceptions.AdapterError`
        subclass on failure.
        """
        url = self._url(path)
        merged_headers = self._headers(headers)
        last_exc: Optional[Exception] = None

        for attempt in range(self.max_retries + 1):
            response = self.session.request(
                method.upper(),
                url,
                params=params,
                json=json,
                data=data,
                headers=merged_headers,
                timeout=self.timeout,
            )
            status = response.status_code

            if 200 <= status < 300:
                if not response.content:
                    return None
                try:
                    return response.json()
                except ValueError:
                    return response.text

            if status in (401, 403):
                raise AuthError(
                    f"Authentication failed ({status}) for {method} {url}: "
                    f"{_safe_body(response)}"
                )

            if status == 404:
                raise NotFoundError(f"Not found (404) for {method} {url}")

            retry_after = self._parse_retry_after(response)

            if status == 429:
                last_exc = RateLimitError(
                    f"Rate limited (429) for {method} {url}", retry_after=retry_after
                )
                if attempt < self.max_retries:
                    self._sleep(self._backoff_seconds(attempt, retry_after))
                    continue
                raise last_exc

            if 500 <= status < 600:
                last_exc = ApiError(
                    f"Server error ({status}) for {method} {url}: "
                    f"{_safe_body(response)}",
                    status_code=status,
                )
                if attempt < self.max_retries:
                    self._sleep(self._backoff_seconds(attempt, retry_after))
                    continue
                raise last_exc

            raise ApiError(
                f"Unexpected response ({status}) for {method} {url}: "
                f"{_safe_body(response)}",
                status_code=status,
            )

        # Should be unreachable, but keep the type checker honest.
        if last_exc is not None:
            raise last_exc
        raise ApiError(f"Request failed for {method} {url}")

    def get(self, path: str, **kwargs: Any) -> Any:
        return self.request("GET", path, **kwargs)

    def post(self, path: str, **kwargs: Any) -> Any:
        return self.request("POST", path, **kwargs)

    # -- pagination -----------------------------------------------------------

    def paginate(
        self,
        path: str,
        *,
        params: Optional[Mapping[str, Any]] = None,
        items_key: str,
        extract_next: Callable[[Any, Dict[str, Any]], Optional[Dict[str, Any]]],
        method: str = "GET",
    ) -> Iterator[Any]:
        """Yield items across pages.

        ``items_key`` is a dotted path into each page's JSON pointing at the
        list of records. ``extract_next`` receives the page payload and the
        current params and returns the next page's params, or ``None`` when
        the last page has been reached.
        """
        current_params: Dict[str, Any] = dict(params or {})
        while True:
            page = self.request(method, path, params=current_params)
            for item in _dig_list(page, items_key):
                yield item
            next_params = extract_next(page, current_params)
            if not next_params:
                return
            current_params = next_params


def _dig_list(payload: Any, dotted_key: str) -> list:
    """Follow a dotted path into ``payload`` and return a list (or [])."""
    node: Any = payload
    for part in dotted_key.split("."):
        if isinstance(node, Mapping) and part in node:
            node = node[part]
        else:
            return []
    if node is None:
        return []
    if isinstance(node, list):
        return node
    return [node]


def _safe_body(response: requests.Response, limit: int = 500) -> str:
    try:
        text = response.text or ""
    except Exception:  # pragma: no cover - defensive
        return "<unreadable body>"
    return text[:limit]


__all__ = ["HttpTransport"]
