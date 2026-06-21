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
from typing import Any, Callable, Dict, Iterable, List, Optional, Sequence, Tuple


@dataclass(frozen=True)
class FieldDelta:
    """A single field that differs between the left and right record."""

    field: str
    left: Any
    right: Any


@dataclass
class Mismatch:
    """A business key present on both sides whose compared fields differ."""

    key: str
    deltas: List[FieldDelta] = field(default_factory=list)


@dataclass
class DiffReport:
    """The result of diffing two sets of normalized records.

    ``left_only`` / ``right_only`` hold business keys seen on only one side.
    ``mismatched`` holds keys present on both sides whose compared fields
    differ. ``matched`` is the count of keys that agreed on every field.
    """

    left_label: str
    right_label: str
    left_only: List[str] = field(default_factory=list)
    right_only: List[str] = field(default_factory=list)
    mismatched: List[Mismatch] = field(default_factory=list)
    matched: int = 0

    @property
    def in_sync(self) -> bool:
        """True when neither side has unique keys and nothing mismatched."""
        return not self.left_only and not self.right_only and not self.mismatched

    def summary(self) -> str:
        return (
            f"{self.left_label} vs {self.right_label}: "
            f"{self.matched} matched, {len(self.mismatched)} mismatched, "
            f"{len(self.left_only)} only-{self.left_label}, "
            f"{len(self.right_only)} only-{self.right_label}"
        )


def _normalize_value(value: Any) -> Any:
    """Make values comparable across providers (Decimal-aware, str-folded)."""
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
    left_label: str = "left",
    right_label: str = "right",
) -> DiffReport:
    """Diff two iterables of normalized records by a business ``key``.

    ``key`` extracts the join key from a record (e.g. the invoice number).
    Records whose key is ``None`` are skipped. ``fields`` is the list of
    attribute names compared when a key is present on both sides.
    """
    left_index: Dict[str, Any] = {}
    right_index: Dict[str, Any] = {}
    for rec in left:
        k = key(rec)
        if k is not None:
            left_index[k] = rec
    for rec in right:
        k = key(rec)
        if k is not None:
            right_index[k] = rec

    report = DiffReport(left_label=left_label, right_label=right_label)
    report.left_only = sorted(set(left_index) - set(right_index))
    report.right_only = sorted(set(right_index) - set(left_index))

    for k in sorted(set(left_index) & set(right_index)):
        lrec, rrec = left_index[k], right_index[k]
        deltas: List[FieldDelta] = []
        for fname in fields:
            lval = _normalize_value(getattr(lrec, fname, None))
            rval = _normalize_value(getattr(rrec, fname, None))
            if lval != rval:
                deltas.append(FieldDelta(field=fname, left=lval, right=rval))
        if deltas:
            report.mismatched.append(Mismatch(key=k, deltas=deltas))
        else:
            report.matched += 1
    return report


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
    "render_report",
]
