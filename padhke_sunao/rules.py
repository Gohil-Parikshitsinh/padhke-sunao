"""Deterministic post-checks. Anything suspicious that the model marked READ is demoted to UNCLEAR.

Principle ("zero silent errors"): a rule may only make us MORE cautious (READ -> UNCLEAR), never less.
"""
from __future__ import annotations

import copy
import re
from datetime import date

from padhke_sunao.schema import DocResult, DocType, ExtractedField, FieldStatus

# Fields each document type must have. If missing they become UNCLEAR, never silently skipped.
REQUIRED_FIELDS: dict[str, tuple[str, ...]] = {
    DocType.ELECTRICITY_BILL.value: ("amount", "due_date"),
    DocType.BANK_LETTER.value: ("action",),
    DocType.SCHEME_NOTICE.value: ("action",),
    DocType.LEGAL_NOTICE.value: ("action", "due_date"),
    DocType.UNKNOWN.value: (),
}

MAX_DATE_DISTANCE_DAYS = 730      # ~2 years either side of today
MAX_AMOUNT = 1e8                  # Rs 10 crore: anything above is almost certainly a misread
DATE_PASSED_REASON = "date has passed"
REQUIRED_MISSING_REASON = "required field not found"

_AMOUNT_RE = re.compile(r"^-?\d+\.\d{2}$")
_DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")


def required_fields(doc_type: str | None) -> tuple[str, ...]:
    return REQUIRED_FIELDS.get(doc_type or "", ())


def _demote(f: ExtractedField, reason: str) -> None:
    f.status = FieldStatus.UNCLEAR
    f.reason = f"failed rule: {reason}"


def _check_amount(f: ExtractedField) -> None:
    if not _AMOUNT_RE.match(f.value or ""):
        _demote(f, "amount not in normalized form")
        return
    v = float(f.value)
    if v <= 0:
        _demote(f, "amount is zero or negative")
    elif v > MAX_AMOUNT:
        _demote(f, "amount implausibly large")


def _check_due_date(f: ExtractedField, today: date) -> None:
    try:
        if not _DATE_RE.match(f.value or ""):
            raise ValueError
        d = date.fromisoformat(f.value)
    except ValueError:
        _demote(f, "not a valid date")
        return
    if abs((d - today).days) > MAX_DATE_DISTANCE_DAYS:
        _demote(f, "implausible date (more than 2 years from today)")
    elif d < today:
        f.reason = DATE_PASSED_REASON  # still READ: the value is right, the person just needs to know


def apply_safety_rules(result: DocResult, today: date) -> DocResult:
    """Return a new DocResult with suspicious READ fields demoted to UNCLEAR. Input is not modified."""
    out = copy.deepcopy(result)
    fields = out.fields

    for f in fields.values():
        if f.status is FieldStatus.READ and (f.value is None or not str(f.value).strip()):
            _demote(f, "status read but value empty")

    dt = fields.get("doc_type")
    if dt is not None and dt.status is FieldStatus.READ:
        if dt.value not in {d.value for d in DocType} or dt.value == DocType.UNKNOWN.value:
            _demote(dt, "document type could not be identified")
    elif dt is None:
        fields["doc_type"] = ExtractedField("doc_type", None, FieldStatus.UNCLEAR, "failed rule: document type missing")

    amt = fields.get("amount")
    if amt is not None and amt.status is FieldStatus.READ:
        _check_amount(amt)

    due = fields.get("due_date")
    if due is not None and due.status is FieldStatus.READ:
        _check_due_date(due, today)

    dt = fields["doc_type"]
    if dt.status is FieldStatus.READ:
        for name in required_fields(dt.value):
            f = fields.get(name)
            if f is None:
                fields[name] = ExtractedField(name, None, FieldStatus.UNCLEAR, REQUIRED_MISSING_REASON)
            elif f.status is FieldStatus.ABSENT:
                f.status = FieldStatus.UNCLEAR
                f.reason = REQUIRED_MISSING_REASON
    return out
