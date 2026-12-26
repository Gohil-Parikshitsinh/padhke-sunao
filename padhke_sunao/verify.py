"""Verify before speaking: re-read the high-risk fields (amount, due_date) with a short second question.

After extraction + safety rules, every READ amount / due_date is asked about again on the same image. The field
stays READ only if the second answer normalizes to exactly the same value. A disagreement, an UNCLEAR answer, an
answer we cannot normalize, or a failed model call demotes the field to UNCLEAR ("failed verification").
Verification can only demote, never promote. Cost: up to 2 extra (short-answer) model calls per document.

Both answers are kept in the stored raw output (parser.pack_raw) so evaluation can rebuild the no-verify result
offline from the same run (undo_verification).
"""
from __future__ import annotations

import copy
import logging
import re
from typing import Optional

from padhke_sunao.parser import (
    _DATE_PATTERNS,
    _build_field,
    _extract_json,
    _norm_key,
    normalize_amount,
    normalize_date,
    unpack_raw,
)
from padhke_sunao.schema import DocResult, ExtractedField, FieldStatus

log = logging.getLogger(__name__)

VERIFY_FIELDS = ("amount", "due_date")
VERIFY_FAILED_REASON = "failed verification"

VERIFY_PROMPTS = {
    "amount": (
        "Look at this document. Read only the total amount payable printed on it, exactly as printed "
        "(digits, commas, decimals). Reply with only that amount and nothing else. "
        "If any digit is not clearly legible, reply UNCLEAR."
    ),
    "due_date": (
        "Look at this document. Read only the last date printed on it (the due date, or the last date to pay, "
        "respond or appear), exactly as printed. Reply with only that date and nothing else. "
        "If any part of it is not clearly legible, reply UNCLEAR."
    ),
}

_UNCLEAR_RE = re.compile(
    r"\bunclear\b|\billegible\b|not\s+(clearly\s+)?(legible|readable|visible)|"
    r"\b(cannot|can't|can not|unable to)\s+(read|see|determine|find)\b|\bnot\s+(found|present|mentioned)\b",
    re.I,
)
_AMOUNT_TOKEN_RE = re.compile(r"(?:₹|\brs\b\.?|\binr\b)?\s*\d[\d,]*(?:\.\d+)?(?:\s*/-)?", re.I)


def extract_amount(text: str) -> Optional[str]:
    """The single amount in a short answer ('Rs. 1,240.00', 'Total: ₹1240/-'). None if zero or several."""
    for rx, _ in _DATE_PATTERNS:  # dates are not amounts
        text = rx.sub(" ", text)
    found = set()
    for m in _AMOUNT_TOKEN_RE.finditer(text):
        tok = m.group(0).strip()
        norm = normalize_amount(tok)
        if norm is None:
            return None  # something number-like we cannot read with certainty -> do not trust the answer
        found.add(norm)
    return found.pop() if len(found) == 1 else None


def answer_value(field: str, answer: Optional[str]) -> tuple[Optional[str], str]:
    """Normalize a verification answer. Returns (value, outcome) with outcome 'value' or 'unclear'."""
    if answer is None or not str(answer).strip():
        return None, "unclear"
    text = str(answer).strip()
    obj = _extract_json(text)  # the model may answer in JSON (e.g. repeating the extraction object)
    if obj is not None:
        lowered = {_norm_key(k): v for k, v in obj.items()}
        entry = lowered.get(field, obj if "value" in lowered else None)
        if entry is not None:
            f = _build_field(field, entry)
            return (f.value, "value") if f.status is FieldStatus.READ else (None, "unclear")
    if _UNCLEAR_RE.search(text):
        return None, "unclear"
    value = extract_amount(text) if field == "amount" else normalize_date(text)
    return (value, "value") if value is not None else (None, "unclear")


def verify_fields(result: DocResult, image_path: str, client, fields: tuple[str, ...] = VERIFY_FIELDS
                  ) -> tuple[DocResult, dict]:
    """Second-read every READ field in `fields`. Returns (new DocResult, verification info). Never raises."""
    out = copy.deepcopy(result)
    info: dict[str, dict] = {}
    for name in fields:
        f = out.fields.get(name)
        if f is None or f.status is not FieldStatus.READ:
            continue
        rec = {"first_value": f.value, "first_reason": f.reason, "answer": None, "second_value": None}
        try:
            rec["answer"] = client.generate(image_path, VERIFY_PROMPTS[name])
            second, kind = answer_value(name, rec["answer"])
            rec["second_value"] = second
            if kind == "unclear":
                rec["outcome"], detail = "unclear", "second reading unclear"
            elif second == f.value:
                rec["outcome"], detail = "agree", None
            else:
                rec["outcome"], detail = "disagree", f"second reading gave {second}"
        except Exception as e:  # a failed check must never leave an unchecked value READ
            log.warning("verification call failed for %s/%s: %s: %s", image_path, name, type(e).__name__, e)
            rec["outcome"], rec["error"] = "error", f"{type(e).__name__}: {e}"[:200]
            detail = "verification call failed"
        if detail:
            f.status = FieldStatus.UNCLEAR
            f.reason = f"{VERIFY_FAILED_REASON}: {detail}"
        info[name] = rec
    return out, info


def undo_verification(result: DocResult) -> tuple[DocResult, bool]:
    """Rebuild what the pipeline would have produced with verify=False. Returns (result, had_verification_info)."""
    out = copy.deepcopy(result)
    _, info = unpack_raw(result.raw_model_output)
    if info is None:
        return out, False
    for name, rec in info.items():
        if rec.get("outcome") != "agree":
            out.fields[name] = ExtractedField(name, rec.get("first_value"), FieldStatus.READ, rec.get("first_reason"))
    return out, True
