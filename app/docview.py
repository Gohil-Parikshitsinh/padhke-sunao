"""One document, ready to show or to hand to an agent: fields with status, verification, urgency, summary.

Shared by the Gradio screens (app/screens.py), the static export and the MCP tools (app/mcp_tools.py), so all
three apply the same rule: an UNCLEAR field never carries a value, anywhere.
"""
from __future__ import annotations

import inspect
import re
from dataclasses import dataclass, field
from datetime import date
from typing import Optional

from padhke_sunao import templates
from padhke_sunao.parser import unpack_raw
from padhke_sunao.schema import FIELD_NAMES, DocResult, FieldStatus

from app.cache import DemoDoc

LANGS = ("gu", "hi", "en")
UI = {
    "gu": {
        "lang": "ગુજરાતી", "fields": {"doc_type": "શું છે", "issuer": "કોણે મોકલ્યું", "amount": "રકમ",
                                       "due_date": "છેલ્લી તારીખ", "action": "શું કરવું", "penalty": "ચૂકી જાઓ તો"},
        "unclear_value": "સ્પષ્ટ નથી", "show": "કોઈને બતાવો", "ask": "પ્રશ્ન પૂછો",
        "check_title": "કૃપા કરીને આ ચકાસી આપો", "done": "થઈ ગયું", "unknown_doc": "ઓળખાયું નથી",
    },
    "hi": {
        "lang": "हिन्दी", "fields": {"doc_type": "क्या है", "issuer": "किसने भेजा", "amount": "रकम",
                                     "due_date": "आखिरी तारीख", "action": "क्या करना है", "penalty": "चूकने पर"},
        "unclear_value": "साफ़ नहीं", "show": "किसी को दिखाएँ", "ask": "सवाल पूछें",
        "check_title": "कृपया यह जाँच दीजिए", "done": "हो गया", "unknown_doc": "पहचाना नहीं गया",
    },
    "en": {
        "lang": "English", "fields": {"doc_type": "What is it", "issuer": "Who sent it", "amount": "Amount",
                                      "due_date": "Last date", "action": "What to do", "penalty": "If you miss it"},
        "unclear_value": "Not clear", "show": "Show someone", "ask": "Ask a question",
        "check_title": "Please check this for me", "done": "Done", "unknown_doc": "Not identified",
    },
}
CHECK_TITLES = (UI["gu"]["check_title"], UI["hi"]["check_title"], UI["en"]["check_title"])


@dataclass
class FieldView:
    name: str
    label: str
    status: str                  # read | unclear  (absent fields are not listed)
    value: Optional[str]         # display value; ALWAYS None when unclear
    raw_value: Optional[str]     # normalized value; ALWAYS None when unclear
    verified: bool = False       # "Read twice": the second reading agreed
    reason: Optional[str] = None


@dataclass
class DocView:
    doc_id: str
    lang: str
    doc_type: str
    doc_name: str
    issuer: Optional[str]
    fields: list[FieldView]
    summary: str
    urgency_level: str
    urgency_days: Optional[int]
    urgency_label: str
    unclear: list[str] = field(default_factory=list)
    verified: list[str] = field(default_factory=list)
    audio: Optional[str] = None
    image: Optional[str] = None


_NUM_RE = re.compile(r"\d[\d,./-]*")


def safe_reason(reason: Optional[str]) -> str:
    """Why a field is unclear, WITHOUT any value: e.g. TL-1's 'failed verification: second reading gave 5120.00'
    would otherwise hand a candidate number to a person or an agent."""
    r = (reason or "").strip()
    if not r:
        return "could not be read"
    if r.startswith("failed verification"):
        return "read twice, the two readings did not agree"
    r = r.replace("failed rule: ", "")
    return _NUM_RE.sub("…", r)


def verified_fields(result: DocResult) -> set[str]:
    """Fields whose verification (TL-1 verify step: second reading) agreed AND that are still READ."""
    _, info = unpack_raw(result.raw_model_output)
    out = set()
    for name, rec in (info or {}).items():
        if isinstance(rec, dict) and rec.get("outcome") == "agree" and result.get(name).status is FieldStatus.READ:
            out.add(name)
    return out


def display_value(name: str, value: str, lang: str, doc_type: str = "") -> str:
    try:
        if name == "amount":
            rupees, _, paise = value.partition(".")
            s = "₹" + templates._indian_group(int(rupees))
            return s + (f".{paise}" if paise and int(paise) else "")
        if name == "due_date":
            return templates.speak_date(value, lang)
        if name == "doc_type":
            return doc_name(value, lang)
        if name == "action" and lang != "en":
            key = templates._map_action(value, doc_type)
            if key:
                return templates.ACTION_PHRASES[lang][key]
        if name == "penalty" and lang != "en":
            phrase = templates._penalty_phrase(value, lang)
            if phrase:
                return phrase
    except (ValueError, TypeError, KeyError, AttributeError):
        pass
    return value


def doc_name(doc_type: str, lang: str) -> str:
    name = templates.DOC_NAMES.get(lang, {}).get(doc_type)
    if not name:
        return UI[lang]["unknown_doc"]
    if lang == "en":
        name = name.split(" ", 1)[1] if name.startswith(("a ", "an ")) else name
        name = name[0].upper() + name[1:]
    return name


def _urgency(result: DocResult, today: date, lang: str) -> tuple[str, Optional[int], str]:
    try:
        from padhke_sunao.urgency import assess_urgency, urgency_label

        u = assess_urgency(result, today)
        return u.level, u.days_left, urgency_label(u, lang)
    except ImportError:  # TL-1 module missing: no urgency chip rather than a crash
        return "unknown", None, ""


def summary_for(doc: DemoDoc, lang: str, today: date) -> str:
    """The cached summary (what was spoken on Kaggle) if there is one, else rendered now from the result."""
    if doc.summaries.get(lang):
        return doc.summaries[lang]
    kw = {"today": today} if "today" in inspect.signature(templates.render_summary).parameters else {}
    return templates.render_summary(doc.result, lang, **kw)


def build(doc: DemoDoc, lang: str, today: date) -> DocView:
    if lang not in UI:
        raise ValueError(f"lang must be one of {LANGS}")
    res = doc.result
    ver = verified_fields(res)
    dt = res.get("doc_type")
    doc_type = dt.value if dt.status is FieldStatus.READ and dt.value else "unknown"
    fields = []
    for name in FIELD_NAMES:
        f = res.get(name)
        if f.status is FieldStatus.ABSENT:
            continue
        read = f.status is FieldStatus.READ and f.value is not None
        fields.append(FieldView(
            name=name, label=UI[lang]["fields"][name], status="read" if read else "unclear",
            value=display_value(name, f.value, lang, doc_type) if read else None,
            raw_value=f.value if read else None, verified=name in ver and read,
            reason=(f.reason or None) if read else safe_reason(f.reason),
        ))
    level, days, label = _urgency(res, today, lang)
    iss = res.get("issuer")
    return DocView(
        doc_id=doc.doc_id, lang=lang, doc_type=doc_type, doc_name=doc_name(doc_type, lang),
        issuer=iss.value if iss.status is FieldStatus.READ else None, fields=fields,
        summary=summary_for(doc, lang, today), urgency_level=level, urgency_days=days, urgency_label=label,
        unclear=[f.name for f in fields if f.status == "unclear"],
        verified=sorted(f.name for f in fields if f.verified),
        audio=doc.audio.get(lang), image=doc.image,
    )


def cache_today(cache, fallback: Optional[date] = None) -> date:
    """'today' for urgency: run_info.json of the results (the day Patram read them), else fallback, else today."""
    t = (cache.run_info or {}).get("today")
    if t:
        try:
            return date.fromisoformat(str(t))
        except ValueError:
            pass
    return fallback or date.today()
