"""Agent access to Padhke Sunao: plain Python functions, also served as MCP tools by `python -m app.demo --mcp`.

Every result spells out what was NOT read: unclear fields carry status "unclear", value null, a reason, and are
listed in "do_not_act_on". An agent must never fill those in, guess them, or act on them; it should ask a person
to read that part of the paper.
"""
from __future__ import annotations

from datetime import date
from pathlib import Path
from typing import Any, Callable, Optional

from app import docview
from app.cache import IMAGE_EXTS, Cache, DemoDoc

AGENT_RULE = ("Fields listed in do_not_act_on could NOT be read from the paper. Their value is deliberately null. "
              "Do not guess, infer or fill them in, and do not take any action that depends on them; ask a person "
              "to read that part of the paper.")

_CTX: dict[str, Any] = {"cache": None, "today": None, "live_runner": None}


def configure(cache: Cache, today: date, live_runner: Optional[Callable[[str], DemoDoc]] = None) -> None:
    """Point the tools at a loaded results cache (called by app.demo at start-up)."""
    _CTX.update(cache=cache, today=today, live_runner=live_runner)


def _cache() -> Cache:
    if _CTX["cache"] is None:
        raise RuntimeError("mcp_tools not configured: start with `python -m app.demo --mcp`")
    return _CTX["cache"]


def _lang(lang: str) -> str:
    return lang if lang in docview.LANGS else "en"


def _urgency(v: docview.DocView) -> dict:
    return {"level": v.urgency_level, "days_left": v.urgency_days, "label": v.urgency_label}


def _doc_dict(doc: DemoDoc, lang: str) -> dict:
    v = docview.build(doc, _lang(lang), _CTX["today"] or date.today())
    return {
        "doc_id": v.doc_id,
        "doc_type": v.doc_type,
        "language": v.lang,
        "fields": [
            {"name": f.name, "label": f.label, "status": f.status, "value": f.raw_value,
             "display_value": f.value, "verified_twice": f.verified,
             "reason": f.reason if f.status == "unclear" else None,
             "note": f.reason if f.status == "read" else None}
            for f in v.fields
        ],
        "summary": v.summary,
        "urgency": _urgency(v),
        "verified_fields": v.verified,
        "unclear_fields": v.unclear,
        "do_not_act_on": v.unclear,
        "instruction": AGENT_RULE,
    }


def list_documents() -> list[dict]:
    """List every document in the loaded results.

    Returns:
        One entry per document: doc_id, doc_type, urgency {level: urgent|soon|normal|unknown, days_left, label},
        unclear_fields and do_not_act_on (fields that could not be read and must not be acted on).
    """
    out = []
    for d in _cache().docs:
        v = docview.build(d, "en", _CTX["today"] or date.today())
        out.append({"doc_id": d.doc_id, "doc_type": v.doc_type, "urgency": _urgency(v),
                    "unclear_fields": v.unclear, "do_not_act_on": v.unclear})
    return out


def get_document(doc_id: str, lang: str = "en") -> dict:
    """Get one document: every field with its status, the spoken summary, urgency and which values were read twice.

    Args:
        doc_id: document id from list_documents, e.g. "ps_009".
        lang: "en", "gu" (Gujarati) or "hi" (Hindi) for labels and the summary.

    Returns:
        fields [{name, label, status: read|unclear, value (null when unclear), display_value, verified_twice,
        reason}], summary, urgency, verified_fields, unclear_fields, do_not_act_on and an instruction.
        On an unknown doc_id: {"error": ...}.
    """
    try:
        return _doc_dict(_cache().by_id(doc_id), lang)
    except KeyError:
        return {"error": f"unknown doc_id {doc_id!r}; call list_documents first", "do_not_act_on": []}


def ask(doc_id: str, question: str, lang: str = "en") -> dict:
    """Ask a question about one document (amount, last date, what to do, who sent it, penalty, document type).

    Args:
        doc_id: document id from list_documents.
        question: the question in Gujarati, Hindi or English, e.g. "How much do I have to pay?".
        lang: language of the answer: "en", "gu" or "hi".

    Returns:
        {text, intent, field, status: read|unclear|absent|unknown_question, verified_twice, unclear_fields,
        do_not_act_on, instruction}. When status is "unclear" the answer contains no value: tell the person to
        get that part checked.
    """
    from padhke_sunao.qa import answer_question

    try:
        doc = _cache().by_id(doc_id)
    except KeyError:
        return {"error": f"unknown doc_id {doc_id!r}; call list_documents first", "do_not_act_on": []}
    today = _CTX["today"] or date.today()
    v = docview.build(doc, _lang(lang), today)
    a = answer_question(doc.result, question, _lang(lang), today=today)
    return {"text": a.text, "intent": a.intent, "field": a.field, "status": a.status,
            "verified_twice": bool(a.field and a.field in v.verified), "unclear_fields": v.unclear,
            "do_not_act_on": v.unclear, "instruction": AGENT_RULE}


def read_document(image_path: str, lang: str = "en") -> dict:
    """Read a new photo of a paper with Patram 1.5 (only when the demo runs with --live on a GPU machine).

    Args:
        image_path: path to the photo on the machine running the demo.
        lang: "en", "gu" or "hi".

    Returns:
        The same shape as get_document, or {"error": ...} when live reading is not available.
    """
    runner = _CTX["live_runner"]
    if runner is None:
        return {"error": "read_document needs live mode: start `python -m app.demo --live --mcp` on a machine with "
                         "a CUDA GPU. In replay mode only the cached documents (list_documents) are available.",
                "do_not_act_on": []}
    path = _photo_path(image_path)
    if path is None:  # one generic error for every rejection: no file-existence/type oracle for remote callers
        return {"error": READ_ERROR, "do_not_act_on": []}
    try:
        return _doc_dict(runner(path), lang)
    except Exception:  # noqa: BLE001 - exception text could reveal host details; keep the generic error
        return {"error": READ_ERROR, "do_not_act_on": []}


MAX_READ_BYTES = 20 * 1024 * 1024
READ_ERROR = (f"could not read that path as a photo of a paper ({', '.join(IMAGE_EXTS)} file of at most "
              f"{MAX_READ_BYTES // (1024 * 1024)} MB)")


def _photo_path(image_path: str) -> Optional[str]:
    """Security guardrail: only an existing, size-capped image file that Pillow recognises is handed to the model."""
    try:
        p = Path(str(image_path)).expanduser().resolve(strict=True)
        if not p.is_file() or p.suffix.lower() not in IMAGE_EXTS or p.stat().st_size > MAX_READ_BYTES:
            return None
        from PIL import Image

        with Image.open(p) as im:
            im.verify()
        return str(p)
    except Exception:  # noqa: BLE001
        return None


TOOLS = (list_documents, get_document, ask, read_document)
