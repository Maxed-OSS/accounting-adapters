import pytest
import responses

from accounting_adapters.exceptions import (
    AuthError,
    NotFoundError,
    RateLimitError,
)
from accounting_adapters.transport import HttpTransport


def _transport(**kwargs):
    sleeps = []
    kwargs.setdefault("sleep", lambda s: sleeps.append(s))
    t = HttpTransport("https://api.test.local", token="tok", **kwargs)
    return t, sleeps


@responses.activate
def test_bearer_token_header_sent():
    responses.add(responses.GET, "https://api.test.local/ping", json={"ok": True})
    t, _ = _transport()
    assert t.get("/ping") == {"ok": True}
    assert responses.calls[0].request.headers["Authorization"] == "Bearer tok"


@responses.activate
def test_auth_error_on_401():
    responses.add(responses.GET, "https://api.test.local/x", status=401, json={})
    t, _ = _transport()
    with pytest.raises(AuthError):
        t.get("/x")


@responses.activate
def test_not_found_on_404():
    responses.add(responses.GET, "https://api.test.local/x", status=404, json={})
    t, _ = _transport()
    with pytest.raises(NotFoundError):
        t.get("/x")


@responses.activate
def test_retry_then_success_on_429():
    responses.add(
        responses.GET,
        "https://api.test.local/x",
        status=429,
        headers={"Retry-After": "2"},
        json={},
    )
    responses.add(responses.GET, "https://api.test.local/x", json={"ok": 1})
    t, sleeps = _transport(max_retries=3)
    assert t.get("/x") == {"ok": 1}
    assert sleeps == [2.0]  # honored Retry-After


@responses.activate
def test_rate_limit_exhausted_raises():
    for _ in range(5):
        responses.add(responses.GET, "https://api.test.local/x", status=429, json={})
    t, _ = _transport(max_retries=2)
    with pytest.raises(RateLimitError):
        t.get("/x")


@responses.activate
def test_5xx_retried_then_raises():
    for _ in range(5):
        responses.add(responses.GET, "https://api.test.local/x", status=503, json={})
    t, sleeps = _transport(max_retries=2)
    with pytest.raises(Exception):
        t.get("/x")
    assert len(sleeps) == 2  # 2 retries before giving up


@responses.activate
def test_paginate_follows_cursor():
    responses.add(
        responses.GET,
        "https://api.test.local/items",
        json={"items": [1, 2], "next": "p2"},
    )
    responses.add(
        responses.GET,
        "https://api.test.local/items",
        json={"items": [3], "next": None},
    )
    t, _ = _transport()

    def extract_next(page, params):
        nxt = page.get("next")
        return {"cursor": nxt} if nxt else None

    out = list(
        t.paginate("/items", items_key="items", extract_next=extract_next)
    )
    assert out == [1, 2, 3]
