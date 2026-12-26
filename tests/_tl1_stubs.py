"""TEMPORARY local stand-ins for TL-1's padhke_sunao.urgency / padhke_sunao.qa (interfaces from the PM brief).

install() only injects them when the real modules are NOT importable, so once TL-1 merges, tests and the
screenshot script automatically run against the real code. Delete this file after TL-1's modules are on main.
"""
from __future__ import annotations

import importlib.util
import sys
import types
from dataclasses import dataclass, field
from datetime import date
from typing import Optional

from padhke_sunao.schema import FieldStatus


@dataclass
class Urgency:
    level: str
    days_left: Optional[int]
    reasons: list = field(default_factory=list)


def assess_urgency(result, today):
    f = result.get("due_date")
    if f.status is not FieldStatus.READ or not f.value:
        return Urgency("unknown", None, ["no readable due date"])
    days = (date.fromisoformat(f.value) - today).days
    level = "urgent" if days <= 3 else "soon" if days <= 10 else "normal"
    return Urgency(level, days, [f"{days} days left"])


_LBL = {
    "gu": {"urgent": "તાત્કાલિક", "soon": "જલ્દી", "normal": "સમય છે", "unknown": "તારીખ સ્પષ્ટ નથી",
           "left": "{n} દિવસ બાકી", "over": "{n} દિવસ વીતી ગયા"},
    "hi": {"urgent": "तुरंत", "soon": "जल्दी", "normal": "समय है", "unknown": "तारीख साफ़ नहीं",
           "left": "{n} दिन बाकी", "over": "{n} दिन बीत गए"},
    "en": {"urgent": "Urgent", "soon": "Soon", "normal": "Not urgent", "unknown": "Date unclear",
           "left": "{n} days left", "over": "{n} days overdue"},
}


def urgency_label(u, lang):
    t = _LBL[lang]
    if u.days_left is None:
        return t[u.level]
    tail = t["left"].format(n=u.days_left) if u.days_left >= 0 else t["over"].format(n=-u.days_left)
    return f"{t[u.level]} · {tail}"


@dataclass
class Answer:
    text: str
    intent: str
    field: Optional[str]
    status: str


INTENTS = ("amount", "due_date", "action", "issuer", "penalty", "doc_type")
_KW = {"amount": ("amount", "રકમ", "रकम", "how much"), "due_date": ("date", "તારીખ", "तारीख", "when"),
       "action": ("do", "કરવું", "करना"), "issuer": ("who", "કોણ", "किसने"),
       "penalty": ("miss", "ચૂક", "चूक", "penalty"), "doc_type": ("what is", "શું છે", "क्या है")}
_Q = {"gu": {"amount": "રકમ કેટલી?", "due_date": "છેલ્લી તારીખ કઈ છે?", "action": "શું કરવું?"},
      "hi": {"amount": "रकम कितनी है?", "due_date": "आखिरी तारीख कब है?", "action": "क्या करना है?"},
      "en": {"amount": "How much is it?", "due_date": "What is the last date?", "action": "What should I do?"}}


def answer_question(result, question, lang, today=None):
    q = question.lower()
    intent = next((i for i, kws in _KW.items() if any(k in q for k in kws)), None)
    if intent is None:
        return Answer("Sorry, I can only answer about this paper.", "unknown", None, "unknown_question")
    f = result.get(intent)
    if f.status is FieldStatus.READ:
        return Answer(f"{intent}: {f.value}", intent, intent, "read")
    if f.status is FieldStatus.UNCLEAR:
        return Answer(f"{intent} could not be read; please get it checked.", intent, intent, "unclear")
    return Answer(f"This paper has no {intent}.", intent, intent, "absent")


def suggested_questions(result, lang):
    return list(_Q[lang].values())


def install() -> None:
    for name, attrs in (
        ("padhke_sunao.urgency", {"Urgency": Urgency, "assess_urgency": assess_urgency, "urgency_label": urgency_label}),
        ("padhke_sunao.qa", {"Answer": Answer, "answer_question": answer_question,
                             "suggested_questions": suggested_questions, "INTENTS": INTENTS}),
    ):
        if name in sys.modules or importlib.util.find_spec(name) is not None:
            continue
        mod = types.ModuleType(name)
        mod.__dict__.update(attrs)
        sys.modules[name] = mod
        import padhke_sunao

        setattr(padhke_sunao, name.rsplit(".", 1)[1], mod)
