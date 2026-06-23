"""Cross-provider diffing over the normalized model.

Once two providers' records are normalized onto the same schema, comparing
them is a single small function rather than per-provider bespoke code. This
module groups normalized records by a stable business key and reports which
keys are present in only one source and which differ on the compared fields.

It is pure and read-only: it inspects normalized records and returns a report.
It never writes anywhere and has no notion of any destination ledger.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from decimal import Decimal
from enum import Enum
from typing import Any, Callable, Dict, Iterable, List, Optional, Sequence, Tuple


def _jsonable(value: Any) -> Any:
    """Coerce a compared value into something ``json.dumps`` accepts.

    ``Decimal`` becomes a string (preserving precision), enums become their
    ``.value``, and everything else is passed through. Keeps ``to_dict()``
    output round-trippable to JSON without a custom encoder.
    """
    if isinstance(value, Decimal):
        return str(value)
    if isinstance(value, Enum):
        return value.value
    return value


@dataclass(frozen=True)
class FieldDelta:
    """A single field that differs between the left and right record."""

    field: str
    left: Any
    right: Any

    def to_dict(self) -> Dict[str, Any]:
        """JSON-serializable view (Decimals -> str, enums -> value)."""
        return {
            "field": self.field,
            "left": _jsonable(self.left),
            "right": _jsonable(self.right),
        }


@dataclass
class Mismatch:
    """A business key present on both sides whose compared fields differ."""

    key: str
    deltas: List[FieldDelta] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        """JSON-serializable view of this mismatch and its field deltas."""
        return {"key": self.key, "deltas": [d.to_dict() for d in self.deltas]}


@dataclass
class DiffReport:
    """The result of diffing two sets of normalized records.

    ``left_only`` / ``right_only`` hold business keys seen on only one side.
    ``mismatched`` holds keys present on both sides whose compared fields
    differ. ``matched`` is the count of keys that agreed on every field.
    ``duplicate_keys`` records any join key that appeared more than once on a
    side (the last record wins, as before, but the collision is now surfaced
    so it does not silently distort the diff).
    """

    left_label: str
    right_label: str
    left_only: List[str] = field(default_factory=list)
    right_only: List[str] = field(default_factory=list)
    mismatched: List[Mismatch] = field(default_factory=list)
    matched: int = 0
    duplicate_keys: Dict[str, List[str]] = field(
        default_factory=lambda: {"left": [], "right": []}
    )

    @property
    def in_sync(self) -> bool:
        """True when neither side has unique keys and nothing mismatched."""
        return not self.left_only and not self.right_only and not self.mismatched

    @property
    def mismatched_count(self) -> int:
        """Number of keys present on both sides whose fields disagree."""
        return len(self.mismatched)

    def summary(self) -> str:
        return (
            f"{self.left_label} vs {self.right_label}: "
            f"{self.matched} matched, {len(self.mismatched)} mismatched, "
            f"{len(self.left_only)} only-{self.left_label}, "
            f"{len(self.right_only)} only-{self.right_label}"
        )

    def to_dict(self) -> Dict[str, Any]:
        """JSON-serializable summary of the whole report.

        Suitable for emitting from a CLI or returning over an API: every value
        is a plain string, number, list, or dict (no Decimals or enums leak
        through). The ``in_sync`` flag and counts are precomputed for callers
        that only want the headline numbers.
        """
        return {
            "left_label": self.left_label,
            "right_label": self.right_label,
            "in_sync": self.in_sync,
            "matched": self.matched,
            "mismatched_count": self.mismatched_count,
            "left_only": list(self.left_only),
            "right_only": list(self.right_only),
            "mismatched": [m.to_dict() for m in self.mismatched],
            "duplicate_keys": {
                "left": list(self.duplicate_keys.get("left", [])),
                "right": list(self.duplicate_keys.get("right", [])),
            },
        }


def _normalize_value(value: Any) -> Any:
    """Make values comparable across providers (Decimal-aware, str-folded).

    Numeric values are coerced to ``Decimal`` so that, for example, ``500`` and
    ``500.00`` compare equal across providers that type amounts differently.
    ``bool`` is intentionally excluded even though it is a subclass of ``int``:
    coercing ``True``/``False`` through ``Decimal`` would both lose the boolean
    semantics of flags like ``is_active`` and raise on the string form.
    """
    if isinstance(value, bool):
        return value
    if isinstance(value, Decimal):
        return value
    if isinstance(value, (int, float)):
        return Decimal(str(value))
    return value


def diff_records(
    left: Iterable[Any],
    right: Iterable[Any],
    *,
    key: Callable[[Any], Optional[str]],
    fields: Sequence[str],
    field_normalizers: Optional[Dict[str, Callable[[Any], Any]]] = None,
    left_label: str = "left",
    right_label: str = "right",
) -> DiffReport:
    """Diff two iterables of normalized records by a business ``key``.

    ``key`` extracts the join key from a record (e.g. the invoice number).
    Records whose key is ``None`` are skipped. ``fields`` is the list of
    attribute names compared when a key is present on both sides.

    ``field_normalizers`` optionally maps a field name to a function applied to
    both sides' values before comparison. Use it to declare that a field is
    equal modulo some transform, for example case-folding a display name so two
    providers that disagree only on capitalization are reported as matched.
    """
    normalizers = field_normalizers or {}
    left_index: Dict[str, Any] = {}
    right_index: Dict[str, Any] = {}
    left_dupes: List[str] = []
    right_dupes: List[str] = []
    for rec in left:
        k = key(rec)
        if k is not None:
            if k in left_index and k not in left_dupes:
                left_dupes.append(k)
            left_index[k] = rec
    for rec in right:
        k = key(rec)
        if k is not None:
            if k in right_index and k not in right_dupes:
                right_dupes.append(k)
            right_index[k] = rec

    report = DiffReport(left_label=left_label, right_label=right_label)
    report.left_only = sorted(set(left_index) - set(right_index))
    report.right_only = sorted(set(right_index) - set(left_index))
    report.duplicate_keys = {
        "left": sorted(left_dupes),
        "right": sorted(right_dupes),
    }

    for k in sorted(set(left_index) & set(right_index)):
        lrec, rrec = left_index[k], right_index[k]
        deltas: List[FieldDelta] = []
        for fname in fields:
            lraw = getattr(lrec, fname, None)
            rraw = getattr(rrec, fname, None)
            fnorm = normalizers.get(fname)
            if fnorm is not None:
                lval, rval = fnorm(lraw), fnorm(rraw)
            else:
                lval = _normalize_value(lraw)
                rval = _normalize_value(rraw)
            if lval != rval:
                # Report the original values, not the normalized ones, so the
                # delta stays human-readable.
                deltas.append(FieldDelta(field=fname, left=lraw, right=rraw))
        if deltas:
            report.mismatched.append(Mismatch(key=k, deltas=deltas))
        else:
            report.matched += 1
    return report


def _casefold_or_none(value: Any) -> Any:
    """Case-fold a string for comparison; pass non-strings through unchanged."""
    return value.casefold() if isinstance(value, str) else value


def diff_invoices(
    left: Iterable[Any],
    right: Iterable[Any],
    *,
    fields: Sequence[str] = ("status", "total", "balance", "currency"),
    left_label: str = "left",
    right_label: str = "right",
) -> DiffReport:
    """Diff two invoice sets, joining on invoice ``number``."""
    return diff_records(
        left,
        right,
        key=lambda inv: inv.number,
        fields=fields,
        left_label=left_label,
        right_label=right_label,
    )


def diff_bills(
    left: Iterable[Any],
    right: Iterable[Any],
    *,
    fields: Sequence[str] = ("status", "total", "balance", "currency"),
    left_label: str = "left",
    right_label: str = "right",
) -> DiffReport:
    """Diff two bill sets, joining on bill ``number``."""
    return diff_records(
        left,
        right,
        key=lambda bill: bill.number,
        fields=fields,
        left_label=left_label,
        right_label=right_label,
    )


def diff_customers(
    left: Iterable[Any],
    right: Iterable[Any],
    *,
    key: Callable[[Any], Optional[str]] = lambda c: (c.name or "").strip().lower() or None,
    fields: Sequence[str] = ("email", "is_active", "balance"),
    left_label: str = "left",
    right_label: str = "right",
) -> DiffReport:
    """Diff two customer sets, joining on a case-folded ``name`` by default."""
    return diff_records(
        left,
        right,
        key=key,
        fields=fields,
        left_label=left_label,
        right_label=right_label,
    )


def diff_accounts(
    left: Iterable[Any],
    right: Iterable[Any],
    *,
    key: Callable[[Any], Optional[str]] = lambda a: (a.code or a.name or "").strip().lower()
    or None,
    fields: Sequence[str] = ("name", "account_type", "currency", "is_active"),
    left_label: str = "left",
    right_label: str = "right",
) -> DiffReport:
    """Diff two charts of accounts.

    Joins on the account ``code`` when present (the stable, human-assigned GL
    number), falling back to a case-folded ``name``. By default it compares the
    fields that matter when reconciling a chart of accounts across two systems:
    the display name, the account type, the currency, and whether the account is
    active.

    The ``name`` comparison is case-insensitive: providers routinely disagree on
    the capitalization of an account's display name ("Cash" vs "cash"), and that
    is not a reconciliation difference worth flagging. A genuine name change
    ("Office Supplies" vs "Office Expenses") is still reported.
    """
    return diff_records(
        left,
        right,
        key=key,
        fields=fields,
        field_normalizers={"name": _casefold_or_none},
        left_label=left_label,
        right_label=right_label,
    )


def diff_transactions(
    left: Iterable[Any],
    right: Iterable[Any],
    *,
    key: Callable[[Any], Optional[str]] = lambda t: t.source_id or None,
    fields: Sequence[str] = ("amount", "currency", "description", "pending"),
    left_label: str = "left",
    right_label: str = "right",
) -> DiffReport:
    """Diff two transaction sets, joining on the upstream ``source_id``.

    Bank-feed transactions carry a stable upstream id, so that is the default
    join key. Pass your own ``key`` (for example a content hash of date and
    amount) when comparing feeds that do not share ids.
    """
    return diff_records(
        left,
        right,
        key=key,
        fields=fields,
        left_label=left_label,
        right_label=right_label,
    )


def _entry_total_debit(entry: Any) -> Decimal:
    return sum((ln.debit for ln in getattr(entry, "lines", [])), Decimal("0"))


def _entry_total_credit(entry: Any) -> Decimal:
    return sum((ln.credit for ln in getattr(entry, "lines", [])), Decimal("0"))


def diff_journal_entries(
    left: Iterable[Any],
    right: Iterable[Any],
    *,
    key: Callable[[Any], Optional[str]] = lambda e: e.source_id or None,
    left_label: str = "left",
    right_label: str = "right",
) -> DiffReport:
    """Diff two sets of journal entries by ``source_id``.

    A journal entry's identity is the upstream id, so that is the default join
    key. Rather than comparing the raw ``lines`` list (whose ordering is not
    meaningful across systems), this compares the fields that actually have to
    agree when reconciling a general journal across two ledgers: the entry date,
    the memo, the currency, and the total debits and total credits. The line
    totals are derived per entry so a re-ordered or re-split set of lines that
    nets to the same debits and credits is correctly reported as matched.
    """
    left_list = list(left)
    right_list = list(right)
    debit_by_id: Dict[int, Decimal] = {}
    credit_by_id: Dict[int, Decimal] = {}
    for entry in (*left_list, *right_list):
        debit_by_id[id(entry)] = _entry_total_debit(entry)
        credit_by_id[id(entry)] = _entry_total_credit(entry)

    left_index: Dict[str, Any] = {}
    right_index: Dict[str, Any] = {}
    left_dupes: List[str] = []
    right_dupes: List[str] = []
    for rec in left_list:
        k = key(rec)
        if k is not None:
            if k in left_index and k not in left_dupes:
                left_dupes.append(k)
            left_index[k] = rec
    for rec in right_list:
        k = key(rec)
        if k is not None:
            if k in right_index and k not in right_dupes:
                right_dupes.append(k)
            right_index[k] = rec

    report = DiffReport(left_label=left_label, right_label=right_label)
    report.left_only = sorted(set(left_index) - set(right_index))
    report.right_only = sorted(set(right_index) - set(left_index))
    report.duplicate_keys = {"left": sorted(left_dupes), "right": sorted(right_dupes)}

    for k in sorted(set(left_index) & set(right_index)):
        lrec, rrec = left_index[k], right_index[k]
        deltas: List[FieldDelta] = []
        for fname in ("entry_date", "memo", "currency"):
            lval = getattr(lrec, fname, None)
            rval = getattr(rrec, fname, None)
            if lval != rval:
                deltas.append(FieldDelta(field=fname, left=lval, right=rval))
        ld, rd = debit_by_id[id(lrec)], debit_by_id[id(rrec)]
        if ld != rd:
            deltas.append(FieldDelta(field="total_debit", left=ld, right=rd))
        lc, rc = credit_by_id[id(lrec)], credit_by_id[id(rrec)]
        if lc != rc:
            deltas.append(FieldDelta(field="total_credit", left=lc, right=rc))
        if deltas:
            report.mismatched.append(Mismatch(key=k, deltas=deltas))
        else:
            report.matched += 1
    return report


def render_report(report: DiffReport) -> str:
    """Render a :class:`DiffReport` as a human-readable multi-line string."""
    lines: List[str] = [report.summary()]
    if report.left_only:
        lines.append(f"  only in {report.left_label}: {', '.join(report.left_only)}")
    if report.right_only:
        lines.append(f"  only in {report.right_label}: {', '.join(report.right_only)}")
    for mismatch in report.mismatched:
        parts: List[Tuple[str, Any, Any]] = [
            (d.field, d.left, d.right) for d in mismatch.deltas
        ]
        rendered = "; ".join(
            f"{fname}: {left!s} != {right!s}" for fname, left, right in parts
        )
        lines.append(f"  ~ {mismatch.key}: {rendered}")
    return "\n".join(lines)


__all__ = [
    "FieldDelta",
    "Mismatch",
    "DiffReport",
    "diff_records",
    "diff_invoices",
    "diff_bills",
    "diff_customers",
    "diff_accounts",
    "diff_transactions",
    "diff_journal_entries",
    "render_report",
]
