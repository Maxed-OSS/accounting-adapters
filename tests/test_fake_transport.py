"""Tests for the offline FakeTransport harness itself.

The FakeTransport (in ``tests/conftest.py``) is a first-class testing feature
of this library: it lets you exercise every adapter's mapping and pagination
deterministically, with no network and no credentials, by pre-queueing the
exact payloads the upstream API would return and asserting on the recorded
calls.
"""

from __future__ import annotations

from accounting_adapters import QuickBooksAdapter

from . import fixtures


def test_queues_responses_in_order(make_fake):
    transport = make_fake([{"a": 1}, {"b": 2}])
    assert transport.get("/first") == {"a": 1}
    assert transport.get("/second") == {"b": 2}


def test_records_calls_for_assertions(make_fake):
    transport = make_fake([fixtures.QBO_CUSTOMERS_PAGE])
    adapter = QuickBooksAdapter("realm-1", "tok", transport=transport)
    adapter.all_customers()
    assert transport.calls[0]["method"] == "GET"
    assert transport.calls[0]["path"] == "/query"
    # The QBO adapter encodes its SELECT in the "query" param.
    assert "Customer" in transport.calls[0]["params"]["query"]


def test_empty_queue_returns_empty_dict(make_fake):
    transport = make_fake([])
    # Exhausted queue yields {} so adapters terminate pagination cleanly.
    assert transport.get("/anything") == {}


def test_no_network_or_credentials_required(make_fake):
    # No token, no base URL reachability, no requests.Session call -- the fake
    # short-circuits request() entirely.
    transport = make_fake([fixtures.QBO_INVOICES_PAGE])
    adapter = QuickBooksAdapter("realm-1", "no-real-token", transport=transport)
    invoices = adapter.all_invoices()
    assert invoices and invoices[0].number == "1037"
