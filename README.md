# accounting-adapters

One normalized interface over public accounting APIs.

`accounting-adapters` gives you a single, provider-agnostic data model for the
core objects every accounting integration has to deal with -- invoices, bills,
journal entries, the chart of accounts, customers, and bank transactions -- and
a small read adapter for each supported public system that maps that system's
wire shape onto the normalized model.

Supported providers:

| Provider          | Normalized objects                                    |
| ----------------- | ----------------------------------------------------- |
| QuickBooks Online | Customers, Chart of Accounts, Invoices, Bills         |
| Xero              | Customers, Chart of Accounts, Invoices, Bills, Journals |
| Bill.com          | Vendors (as Customers), Bills                         |
| TaxDome           | Accounts (as Customers), Invoices                     |
| Plaid             | Bank Transactions                                     |

## Why

Every accounting API has its own object shapes, status vocabularies,
pagination scheme, auth model, and rate-limit behavior. If you integrate more
than one, you end up writing the same plumbing repeatedly and mapping five
different "invoice" shapes by hand.

This library factors out the commodity glue:

- **One normalized model** (Pydantic v2) so downstream code reads one schema.
- **Per-provider adapters** with bearer-token auth plumbing, pagination, and
  exponential-backoff retry on `429` / `5xx` (honoring `Retry-After`).
- **Webhook HMAC verification helpers** for each provider, constant-time.
- **Synthetic fixtures + a fake transport** so the whole thing is testable
  offline with no live credentials.

### Scope (and non-scope)

This library **reads from** the named public systems and normalizes the
results. It deliberately exposes **no destination-ledger write path** beyond
those public systems -- there is no "mirror" or "shadow" ledger here. It is a
read/normalize layer, not a sync engine.

## Install

```bash
pip install accounting-adapters          # from a published wheel
# or, from a checkout:
pip install -e ".[dev]"
```

Requires Python 3.9+.

## Usage

You supply credentials (the OAuth dance / token refresh is your
responsibility). Each adapter exposes streaming `list_*` iterators and eager
`all_*` collectors.

```python
from accounting_adapters import QuickBooksAdapter, XeroAdapter, PlaidAdapter

# QuickBooks Online
qbo = QuickBooksAdapter(realm_id="123456789", access_token="ya29...")
for invoice in qbo.list_invoices():
    print(invoice.provider, invoice.number, invoice.status, invoice.total)

# Xero (tenant id + access token)
xero = XeroAdapter(tenant_id="xyz", access_token="...")
accounts = xero.all_accounts()        # List[ChartOfAccounts], normalized types

# Plaid bank transactions
plaid = PlaidAdapter(
    client_id="...", secret="...", access_token="access-sandbox-...",
    environment="sandbox",
)
for txn in plaid.list_transactions(start_date="2026-01-01"):
    print(txn.posted_at, txn.amount, txn.merchant_name, txn.category)
```

Every record carries `provider`, `source_id` (the upstream id), and an optional
`raw` copy of the original payload for debugging.

### Verifying webhooks

```python
from accounting_adapters.webhooks import verify_xero
from accounting_adapters.exceptions import WebhookVerificationError

# In your webhook handler:
try:
    verify_xero(request_body_bytes, request.headers["x-xero-signature"], webhook_key)
except WebhookVerificationError:
    return 401
```

Helpers exist for QuickBooks, Xero, Bill.com, TaxDome, and Plaid. Comparisons
are constant-time.

### Errors

All adapter errors subclass `AdapterError`:

- `AuthError` -- credentials missing/invalid/expired (`401`/`403`)
- `RateLimitError` -- upstream `429` (carries `retry_after`)
- `NotFoundError` -- `404`
- `ApiError` -- any other non-2xx (carries `status_code`)
- `WebhookVerificationError` -- bad webhook signature
- `MappingError` -- a payload could not be mapped

The transport retries `429`/`5xx` automatically with exponential backoff +
jitter before surfacing these.

## Example

Run the offline example (uses fixtures, no network/credentials):

```bash
python examples/normalize_invoices.py
```

## Development & tests

Tests use hand-written **synthetic** fixtures and a queue-driven fake transport
-- no real credentials or client data are involved.

```bash
pip install -e ".[dev]"
pytest
```

## Architecture

```
src/accounting_adapters/
  models.py          # normalized Pydantic models + enums
  transport.py       # HTTP client: auth, pagination, backoff/retry
  webhooks.py        # per-provider HMAC verification helpers
  exceptions.py      # typed error hierarchy
  providers/
    base.py          # BaseAdapter read interface
    quickbooks.py    # QBO Query API  -> normalized
    xero.py          # Xero Accounting API -> normalized
    billdotcom.py    # Bill.com v3 (AP) -> normalized
    taxdome.py       # TaxDome -> normalized
    plaid.py         # Plaid transactions -> normalized
```

Adding a provider means subclassing `BaseAdapter`, implementing the `list_*`
methods that the upstream supports, and writing the mapping functions from its
payloads to the normalized models.

## License

Apache-2.0. See [LICENSE](LICENSE).
