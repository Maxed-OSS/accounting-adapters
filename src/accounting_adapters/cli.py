"""``accounting-adapters`` command-line interface.

Two verbs over the normalized model, both with ``--json`` for agents:

* ``list``  -- list normalized records of one resource from a source.
* ``diff``  -- diff the same resource across two sources and report the drift.

A source is either the built-in ``--sandbox`` (zero-credential synthetic data,
no network) or a ``--from-json`` file of already-normalized records. The
library itself only ever *reads* from the named public systems; this CLI adds
no write path and, in sandbox mode, touches nothing external at all.

Examples::

    accounting-adapters list --sandbox --provider quickbooks --resource invoices --json
    accounting-adapters diff --sandbox --resource invoices --json
    accounting-adapters providers --json
"""

from __future__ import annotations

import argparse
import json
import sys
from typing import List, Optional, Sequence

from . import __version__
from .diff import (
    diff_accounts,
    diff_bills,
    diff_customers,
    diff_invoices,
    diff_journal_entries,
    diff_transactions,
    render_report,
)
from .models import (
    Bill,
    ChartOfAccounts,
    Customer,
    Invoice,
    JournalEntry,
    Provider,
    Transaction,
)
from .sandbox import RESOURCES, SANDBOX_PROVIDERS, sandbox_records

_MODELS = {
    "invoices": Invoice,
    "bills": Bill,
    "customers": Customer,
    "accounts": ChartOfAccounts,
    "transactions": Transaction,
    "journal_entries": JournalEntry,
}

_DIFFERS = {
    "invoices": diff_invoices,
    "bills": diff_bills,
    "customers": diff_customers,
    "accounts": diff_accounts,
    "transactions": diff_transactions,
    "journal_entries": diff_journal_entries,
}


def _fail(message: str, as_json: bool) -> int:
    if as_json:
        print(json.dumps({"ok": False, "error": {"type": "input_error", "message": message}}))
    else:
        sys.stderr.write(f"error: {message}\n")
    return 2


def _load_from_json(path: str, resource: str) -> List[object]:
    model = _MODELS[resource]
    with open(path, "r", encoding="utf-8") as fh:
        data = json.load(fh)
    if isinstance(data, dict) and "records" in data:
        data = data["records"]
    if not isinstance(data, list):
        raise ValueError("expected a JSON array of records (or an object with a 'records' array)")
    return [model(**rec) for rec in data]


def _dump(records: Sequence[object]) -> List[dict]:
    return [r.model_dump(mode="json") for r in records]


def _cmd_list(args: argparse.Namespace) -> int:
    if args.resource not in _MODELS:
        return _fail(f"unknown resource {args.resource!r}; choose from {', '.join(RESOURCES)}", args.json)
    try:
        if args.sandbox:
            if not args.provider:
                return _fail("--sandbox requires --provider", args.json)
            records = sandbox_records(args.provider, args.resource)
        elif args.from_json:
            records = _load_from_json(args.from_json, args.resource)
        else:
            return _fail(
                "provide a source: --sandbox (with --provider) or --from-json FILE. "
                "Live provider reads require credentials and are not available from this CLI.",
                args.json,
            )
    except (ValueError, OSError) as exc:
        return _fail(str(exc), args.json)

    if args.json:
        print(json.dumps(
            {"ok": True, "resource": args.resource, "count": len(records), "records": _dump(records)},
            indent=2,
        ))
        return 0

    print(f"{args.resource}: {len(records)} record(s)")
    for rec in records:
        ident = getattr(rec, "number", None) or getattr(rec, "name", None) or rec.source_id
        print(f"  [{rec.provider.value}] {ident}")
    return 0


def _cmd_diff(args: argparse.Namespace) -> int:
    if args.resource not in _DIFFERS:
        return _fail(f"unknown resource {args.resource!r}; choose from {', '.join(RESOURCES)}", args.json)
    try:
        if args.sandbox:
            left_label = args.left or "quickbooks"
            right_label = args.right or "xero"
            left = sandbox_records(left_label, args.resource)
            right = sandbox_records(right_label, args.resource)
        elif args.left_json and args.right_json:
            left = _load_from_json(args.left_json, args.resource)
            right = _load_from_json(args.right_json, args.resource)
            left_label = args.left or "left"
            right_label = args.right or "right"
        else:
            return _fail(
                "provide two sources: --sandbox, or --left-json FILE --right-json FILE.",
                args.json,
            )
    except (ValueError, OSError) as exc:
        return _fail(str(exc), args.json)

    report = _DIFFERS[args.resource](left, right, left_label=left_label, right_label=right_label)
    if args.json:
        payload = {"ok": True, "resource": args.resource}
        payload.update(report.to_dict())
        print(json.dumps(payload, indent=2))
    else:
        print(render_report(report))
    return 0


def _cmd_providers(args: argparse.Namespace) -> int:
    payload = {
        "ok": True,
        "providers": [p.value for p in Provider],
        "sandbox_providers": list(SANDBOX_PROVIDERS),
        "resources": list(RESOURCES),
    }
    if args.json:
        print(json.dumps(payload, indent=2))
    else:
        print("supported providers : " + ", ".join(payload["providers"]))
        print("sandbox providers   : " + ", ".join(payload["sandbox_providers"]))
        print("resources           : " + ", ".join(payload["resources"]))
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="accounting-adapters",
        description="List and diff normalized accounting records (with a zero-credential sandbox).",
    )
    parser.add_argument("--version", action="version", version=f"accounting-adapters {__version__}")
    sub = parser.add_subparsers(dest="command")

    p_list = sub.add_parser("list", help="list normalized records of one resource")
    p_list.add_argument("--resource", required=True, choices=sorted(RESOURCES))
    p_list.add_argument("--provider", help=f"sandbox provider ({', '.join(SANDBOX_PROVIDERS)})")
    p_list.add_argument("--sandbox", action="store_true", help="use built-in zero-credential synthetic data")
    p_list.add_argument("--from-json", dest="from_json", help="load normalized records from a JSON file")
    p_list.add_argument("--json", action="store_true", help="emit machine-readable JSON")
    p_list.set_defaults(func=_cmd_list)

    p_diff = sub.add_parser("diff", help="diff a resource across two sources")
    p_diff.add_argument("--resource", required=True, choices=sorted(RESOURCES))
    p_diff.add_argument("--sandbox", action="store_true", help="diff two built-in synthetic providers")
    p_diff.add_argument("--left", help="left label / sandbox provider (default quickbooks)")
    p_diff.add_argument("--right", help="right label / sandbox provider (default xero)")
    p_diff.add_argument("--left-json", dest="left_json", help="left records JSON file")
    p_diff.add_argument("--right-json", dest="right_json", help="right records JSON file")
    p_diff.add_argument("--json", action="store_true", help="emit machine-readable JSON")
    p_diff.set_defaults(func=_cmd_diff)

    p_prov = sub.add_parser("providers", help="list supported providers and resources")
    p_prov.add_argument("--json", action="store_true", help="emit machine-readable JSON")
    p_prov.set_defaults(func=_cmd_providers)

    return parser


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    if not getattr(args, "command", None):
        parser.print_help()
        return 0
    return int(args.func(args) or 0)


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
