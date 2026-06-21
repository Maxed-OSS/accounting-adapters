"""Shared test helpers: a queue-driven fake transport (no network, no creds)."""

from __future__ import annotations

from typing import Any, List

import pytest

from accounting_adapters.transport import HttpTransport


class FakeTransport(HttpTransport):
    """An :class:`HttpTransport` whose requests return pre-queued payloads.

    Each call to :meth:`request` pops the next payload from ``responses`` and
    records the call in ``calls`` for assertions. This lets adapter mapping
    and pagination be tested deterministically without any network or secrets.
    """

    def __init__(self, responses: List[Any]) -> None:
        super().__init__("https://fake.local")
        self._responses = list(responses)
        self.calls: List[dict] = []

    def request(self, method, path, *, params=None, json=None, data=None, headers=None):
        self.calls.append(
            {"method": method, "path": path, "params": params, "json": json}
        )
        if not self._responses:
            return {}
        return self._responses.pop(0)


@pytest.fixture
def make_fake():
    def _make(responses):
        return FakeTransport(responses)

    return _make
