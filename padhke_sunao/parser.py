"""Turn Patram's raw text into a DocResult. Never raises; when in doubt a field becomes UNCLEAR."""
from __future__ import annotations

import ast
import json
import re
from datetime import date
from typing import Any, Optional

from padhke_sunao.rules import REQUIRED_MISSING_REASON, required_fields
from padhke_sunao.schema import FIELD_NAMES, DocResult, DocType, ExtractedField, FieldStatus

UNPARSEABLE_REASON = "unparseable model output"

# ---------------------------------------------------------------- stored raw output (extract + verification)
# With verification on, DocResult.raw_model_output holds a small JSON envelope so ONE results file carries both the
# extraction text and the verification answers (for offline ablations). The marker key comes first, so plain model
# output is never mistaken for an envelope. Every parser entry point unwraps it, so readers see the extraction text.
RAW_ENVELOPE_KEY = "padhke_raw"


def pack_raw(extract_raw: Optional[str], verify_info: dict) -> str:
    return json.dumps({RAW_ENVELOPE_KEY: 1, "extract": extract_raw, "verify": verify_info}, ensure_ascii=False)


def unpack_raw(raw: Optional[str]) -> tuple[Optional[str], Optional[dict]]:
    """(extraction text, verification info or None). Plain model output -> (raw, None)."""
    if isinstance(raw, str) and raw.lstrip().startswith('{"' + RAW_ENVELOPE_KEY + '"'):
        try:
            d = json.loads(raw)
            if isinstance(d, dict) and RAW_ENVELOPE_KEY in d:
                return d.get("extract"), d.get("verify") or {}
        except ValueError:
            pass
    return raw, None

# ---------------------------------------------------------------- JSON extraction

_FENCE_RE = re.compile(r"```(?:json|JSON)?\s*(.*?)```", re.S)
_TRAILING_COMMA_RE = re.compile(r",\s*([}\]])")


def _balanced_object(text: str) -> Optional[str]:
    """Return the first balanced {...} block, respecting quoted strings."""
    start = text.find("{")
    while start != -1:
        depth, quote, esc = 0, None, False
        for i in range(start, len(text)):
            c = text[i]
            if quote:
                if esc:
                    esc = False
                elif c == "\\":
                    esc = True
                elif c == quote:
                    quote = None
            elif c in "\"'":
                quote = c
            elif c == "{":
                depth += 1
            elif c == "}":
                depth -= 1
                if depth == 0:
                    return text[start : i + 1]
        start = text.find("{", start + 1)
    return None


def _loads_lenient(s: str) -> Any:
    s = _TRAILING_COMMA_RE.sub(r"\1", s)
    try:
        return json.loads(s)
    except ValueError:
        pass
    py = re.sub(r"\bnull\b", "None", re.sub(r"\btrue\b", "True", re.sub(r"\bfalse\b", "False", s)))
    try:
        return ast.literal_eval(py)  # handles single-quoted dicts
    except (ValueError, SyntaxError, MemoryError, RecursionError):
        pass
    try:
        return json.loads(s.replace("'", '"'))
    except ValueError:
        return None


def _extract_json(raw: str) -> Optional[dict]:
    raw = unpack_raw(raw)[0]
    if not raw or not raw.strip():
        return None
    candidates = [m.group(1) for m in _FENCE_RE.finditer(raw)] + [raw]
    for cand in candidates:
        block = _balanced_object(cand)
        if block is None:
            continue
        obj = _loads_lenient(block)
        if isinstance(obj, dict):
            if isinstance(obj.get("fields"), dict):
                obj = obj["fields"]
            return obj
    return None


# ---------------------------------------------------------------- normalizers

_CURRENCY_RE = re.compile(r"(₹|\binr\b|\brs\b\.?|\brupees\b|/-|\bonly\b)", re.I)
_PLAIN_NUM_RE = re.compile(r"^-?\d+(\.\d{1,2})?$")
_INDIAN_GROUP_RE = re.compile(r"^-?\d{1,2}(,\d{2})*,\d{3}(\.\d{1,2})?$")
_WESTERN_GROUP_RE = re.compile(r"^-?\d{1,3}(,\d{3})+(\.\d{1,2})?$")


def normalize_amount(value: Any) -> Optional[str]:
    """'₹1,24,000/-' -> '124000.00'. Returns None if it cannot be normalized with certainty."""
    if isinstance(value, bool) or value is None:
        return None
    if isinstance(value, (int, float)):
        return f"{float(value):.2f}"
    s = _CURRENCY_RE.sub(" ", str(value)).strip().rstrip(".").strip()
    s = s.replace(" ", "")
    if not s:
        return None
    if _PLAIN_NUM_RE.match(s) or _INDIAN_GROUP_RE.match(s) or _WESTERN_GROUP_RE.match(s):
        return f"{float(s.replace(',', '')):.2f}"
    return None  # e.g. '1,2,40', '1.240,00', 'one thousand', '12?0', two numbers


_MONTHS = {
    m: i + 1
    for i, names in enumerate(
        [("jan", "january"), ("feb", "february"), ("mar", "march"), ("apr", "april"), ("may",),
         ("jun", "june"), ("jul", "july"), ("aug", "august"), ("sep", "sept", "september"),
         ("oct", "october"), ("nov", "november"), ("dec", "december")]
    )
    for m in names
}
_MON = r"([A-Za-z]{3,9})\.?"
_DATE_PATTERNS = [
    (re.compile(r"\b(\d{4})[-/.](\d{1,2})[-/.](\d{1,2})\b"), "ymd"),
    (re.compile(r"\b(\d{1,2})[-/.](\d{1,2})[-/.](\d{4}|\d{2})\b"), "dmy"),
    (re.compile(r"\b(\d{1,2})(?:st|nd|rd|th)?[\s\-/]*" + _MON + r"[\s,\-/]*(\d{4})\b"), "d_mon_y"),
    (re.compile(r"\b" + _MON + r"[\s\-/]*(\d{1,2})(?:st|nd|rd|th)?[\s,\-/]+(\d{4})\b"), "mon_d_y"),
]


def _to_date(kind: str, g: tuple[str, ...]):
    try:
        if kind == "ymd":
            y, m, d = int(g[0]), int(g[1]), int(g[2])
        elif kind == "dmy":  # Indian convention: day first
            d, m, y = int(g[0]), int(g[1]), int(g[2])
            if len(g[2]) == 2:
                y += 2000
        elif kind == "d_mon_y":
            d, m, y = int(g[0]), _MONTHS.get(g[1].lower()), int(g[2])
        else:
            m, d, y = _MONTHS.get(g[0].lower()), int(g[1]), int(g[2])
        if m is None:
            return "skip"  # word was not a month name (e.g. 'Date 05'): not a date match
        return date(y, m, d)
    except (ValueError, TypeError):
        return None


def normalize_date(value: Any) -> Optional[str]:
    """'05/01/2027', '5 Jan 2027', 'Jan 5, 2027', '2027-01-05' -> '2027-01-05'. None if invalid/ambiguous."""
    if value is None or isinstance(value, (bool, int, float)):
        return None
    s = str(value).strip()
    found: set[date] = set()
    matched_any = False
    for rx, kind in _DATE_PATTERNS:
        for m in rx.finditer(s):
            d = _to_date(kind, m.groups())
            if d == "skip":
                continue
            matched_any = True
            if d is None:
                return None  # something date-shaped but impossible (31/02, 'Jxn') -> do not guess
            found.add(d)
    if not matched_any or len(found) != 1:
        return None  # no date, or two different dates in one value
    return found.pop().isoformat()


_STATUS_MAP = {
    "read": FieldStatus.READ, "clear": FieldStatus.READ, "ok": FieldStatus.READ, "legible": FieldStatus.READ,
    "unclear": FieldStatus.UNCLEAR, "illegible": FieldStatus.UNCLEAR, "uncertain": FieldStatus.UNCLEAR,
    "blurred": FieldStatus.UNCLEAR, "blurry": FieldStatus.UNCLEAR, "partial": FieldStatus.UNCLEAR,
    "unreadable": FieldStatus.UNCLEAR, "low_confidence": FieldStatus.UNCLEAR,
    "absent": FieldStatus.ABSENT, "missing": FieldStatus.ABSENT, "not_present": FieldStatus.ABSENT,
    "not_found": FieldStatus.ABSENT, "none": FieldStatus.ABSENT, "n/a": FieldStatus.ABSENT,
    "not_applicable": FieldStatus.ABSENT,
}

_DOC_TYPE_ALIASES = {
    "electricity": DocType.ELECTRICITY_BILL, "electricity_bill": DocType.ELECTRICITY_BILL,
    "electric_bill": DocType.ELECTRICITY_BILL, "power_bill": DocType.ELECTRICITY_BILL,
    "light_bill": DocType.ELECTRICITY_BILL, "bank": DocType.BANK_LETTER, "bank_letter": DocType.BANK_LETTER,
    "bank_notice": DocType.BANK_LETTER, "scheme": DocType.SCHEME_NOTICE, "scheme_notice": DocType.SCHEME_NOTICE,
    "government_scheme_notice": DocType.SCHEME_NOTICE, "govt_scheme_notice": DocType.SCHEME_NOTICE,
    "legal": DocType.LEGAL_NOTICE, "legal_notice": DocType.LEGAL_NOTICE, "court_notice": DocType.LEGAL_NOTICE,
    "court_summons": DocType.LEGAL_NOTICE, "summons": DocType.LEGAL_NOTICE, "unknown": DocType.UNKNOWN,
    "other": DocType.UNKNOWN,
}


def _norm_key(s: Any) -> str:
    return re.sub(r"[\s\-]+", "_", str(s).strip().lower())


def _normalize_doc_type(value: Any) -> Optional[str]:
    dt = _DOC_TYPE_ALIASES.get(_norm_key(value)) if value is not None else None
    return dt.value if dt else None


# ---------------------------------------------------------------- field building

def _empty(v: Any) -> bool:
    return v is None or (isinstance(v, str) and v.strip().lower() in ("", "null", "none", "n/a"))


def _build_field(name: str, entry: Any) -> ExtractedField:
    if isinstance(entry, dict):
        value = entry.get("value")
        status_raw = entry.get("status")
        reason = entry.get("reason")
        reason = None if _empty(reason) else str(reason)
        if status_raw is None:
            status = FieldStatus.ABSENT if _empty(value) else FieldStatus.READ
        else:
            status = _STATUS_MAP.get(_norm_key(status_raw))
            if status is None:
                return ExtractedField(name, None if _empty(value) else str(value), FieldStatus.UNCLEAR,
                                      f"unknown status '{status_raw}'")
    else:  # bare value, e.g. {"amount": "Rs 500"}
        value, reason = entry, None
        status = FieldStatus.ABSENT if _empty(value) else FieldStatus.READ

    if status is FieldStatus.ABSENT:
        return ExtractedField(name, None, FieldStatus.ABSENT, reason)
    if _empty(value):
        if status is FieldStatus.READ:  # READ but empty: never trust it
            return ExtractedField(name, None, FieldStatus.UNCLEAR, "status read but value empty")
        return ExtractedField(name, None, status, reason)

    is_number = isinstance(value, (int, float)) and not isinstance(value, bool)
    raw_value = value if is_number else str(value).strip()
    normalizer = {"amount": normalize_amount, "due_date": normalize_date, "doc_type": _normalize_doc_type}.get(name)
    if normalizer is None:
        return ExtractedField(name, str(raw_value), status, reason)
    norm = normalizer(raw_value)
    if norm is not None:
        return ExtractedField(name, norm, status, reason)
    if status is FieldStatus.READ:
        what = {"amount": "amount", "due_date": "date", "doc_type": "document type"}[name]
        return ExtractedField(name, str(raw_value), FieldStatus.UNCLEAR, f"could not normalize {what}: {raw_value!r}")
    return ExtractedField(name, str(raw_value), status, reason)  # already unclear: keep raw text for debugging


def _all_unclear(doc_id: str, raw: str) -> DocResult:
    fields = {n: ExtractedField(n, None, FieldStatus.UNCLEAR, UNPARSEABLE_REASON) for n in FIELD_NAMES}
    return DocResult(doc_id, fields, raw_model_output=raw)


def parse_model_output(doc_id: str, raw: str) -> DocResult:
    """Parse raw model text into a DocResult. Never raises."""
    try:
        obj = _extract_json(raw or "")
    except Exception:  # defensive: parsing must never crash the pipeline
        obj = None
    if obj is None:
        return _all_unclear(doc_id, raw)
    lowered = {_norm_key(k): v for k, v in obj.items()}
    if not any(n in lowered for n in FIELD_NAMES):
        return _all_unclear(doc_id, raw)

    fields: dict[str, ExtractedField] = {}
    for name in FIELD_NAMES:
        if name in lowered:
            fields[name] = _build_field(name, lowered[name])
    if "doc_type" not in fields:
        fields["doc_type"] = ExtractedField("doc_type", None, FieldStatus.UNCLEAR, "document type not given")

    dt = fields["doc_type"]
    needed = required_fields(dt.value) if dt.status is FieldStatus.READ else ()
    for name in FIELD_NAMES:
        if name not in fields:
            if name in needed:
                fields[name] = ExtractedField(name, None, FieldStatus.UNCLEAR, REQUIRED_MISSING_REASON)
            else:
                fields[name] = ExtractedField(name, None, FieldStatus.ABSENT, "not in model output")
    return DocResult(doc_id, fields, raw_model_output=raw)
