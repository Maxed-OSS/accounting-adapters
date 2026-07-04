# accounting-adapters for agents

Machine interface for the `accounting-adapters` CLI and library: one normalized
read model over public accounting APIs (QuickBooks Online, Xero, FreshBooks,
Wave, Bill.com, TaxDome, Plaid) plus a cross-provider diff. Read/normalize/compare
only; there is no write path.

## Command

```
accounting-adapters providers [--json]
accounting-adapters list --resource R (--sandbox --provider P | --from-json FILE) [--json]
accounting-adapters diff --resource R (--sandbox [--left P] [--right P] | --left-json FILE --right-json FILE) [--json]
```

- Resources: `invoices`, `bills`, `customers`, `accounts`, `transactions`,
  `journal_entries` (run `providers --json` for the live list).
- `--sandbox` uses built-in synthetic data: zero credentials, zero network.
  Live provider reads need credentials and are library-only, not CLI.
- `--from-json` / `--left-json` / `--right-json` take a JSON array of
  normalized records (or `{"records": [...]}`).

## Output (stdout, JSON with --json)

```json
{"ok": true, "resource": "invoices", "count": 2, "records": [...]}
```

`diff --json` merges a `DiffReport`:

```json
{"ok": true, "resource": "invoices", "left_label": "quickbooks", "right_label": "xero",
 "in_sync": false, "matched": 12, "mismatched_count": 1,
 "left_only": ["1038"], "right_only": [],
 "mismatched": [{"key": "1037", "deltas": [{"field": "status", "left": "paid", "right": "open"}]}],
 "duplicate_keys": {"left": [], "right": []}}
```

## Errors

With `--json`, a usage/input failure prints a JSON envelope to **stdout** and
exits non-zero:

```json
{"ok": false, "error": {"type": "input_error", "message": "--sandbox requires --provider"}}
```

## Exit codes (stable)

| code | meaning |
|---|---|
| 0 | success |
| 2 | usage or input error (bad flags, unknown resource, unreadable file) |

## Python API (canonical)

```python
from accounting_adapters import QuickBooksAdapter, XeroAdapter, diff_invoices
qbo = QuickBooksAdapter(realm_id="...", access_token="...")
report = diff_invoices(qbo.all_invoices(), xero.all_invoices())
report.to_dict()   # JSON-ready, Decimals as strings
```

Typed errors subclass `AdapterError`: `AuthError`, `RateLimitError`,
`NotFoundError`, `ApiError`, `WebhookVerificationError`, `MappingError`.
Unsupported reads raise `NotImplementedError` rather than returning empty.

## Backs the MCP tool

None yet. [maxed-mcp](https://github.com/maxed-oss/maxed-mcp) does not wrap this
CLI today; its `list_capabilities` manifest is the source of truth for what it
fronts. Agents use this CLI directly (`--sandbox --json` needs no credentials).

## Build / test

`pip install -e ".[dev]"`, `pytest` (fully offline, synthetic fixtures).
