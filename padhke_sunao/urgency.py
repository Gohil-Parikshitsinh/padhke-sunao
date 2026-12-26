"""How urgent is this paper? Deterministic, computed only from READ fields (never from an UNCLEAR value).

  urgent : due_date READ and <= 7 days away (or already passed), OR doc_type legal_notice,
           OR the READ action asks for something that cannot wait (disconnection, account freeze, court appearance)
  soon   : due in 8-30 days
  normal : due in more than 30 days
  unknown: due_date UNCLEAR/ABSENT (or not a valid date) and nothing else makes it urgent
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import date
from typing import Optional

from padhke_sunao.schema import DocResult, DocType, FieldStatus

URGENT_DAYS = 7
SOON_DAYS = 30
LEVELS = ("urgent", "soon", "normal", "unknown")

# Only clearly negated instructions ("do not appear") are skipped. Over-flagging urgency is the safe side, so
# "pay without delay to avoid disconnection" stays urgent.
_NEGATION_RE = re.compile(r"\b(do not|don'?t|need not|no need|not required|never)\b", re.I)
_URGENT_ACTIONS = [
    (re.compile(r"disconnect|cut off|reconnect", re.I), "action: disconnection"),
    (re.compile(r"freez|frozen|suspend|\bblocked\b|account\s+(will\s+be\s+|may\s+be\s+)?block", re.I),
     "action: account freeze"),
    (re.compile(r"\bappear\b|\bcourt\b|\bhearing\b|summons", re.I), "action: court appearance"),
]


@dataclass
class Urgency:
    level: str
    days_left: Optional[int]
    reasons: list[str] = field(default_factory=list)


def _days_left(result: DocResult, today: date) -> Optional[int]:
    f = result.get("due_date")
    if f.status is not FieldStatus.READ or not f.value:
        return None
    try:
        return (date.fromisoformat(f.value) - today).days
    except (ValueError, TypeError):
        return None  # not a normalized date -> treated like unclear, never guessed


def assess_urgency(result: DocResult, today: date) -> Urgency:
    reasons: list[str] = []
    days = _days_left(result, today)
    urgent = False
    if days is not None:
        if days < 0:
            urgent = True
            reasons.append("date has passed")
        elif days <= URGENT_DAYS:
            urgent = True
            reasons.append(f"due in {days} days")
    dt = result.get("doc_type")
    if dt.status is FieldStatus.READ and dt.value == DocType.LEGAL_NOTICE.value:
        urgent = True
        reasons.append("legal notice")
    action = result.get("action")
    if action.status is FieldStatus.READ and action.value and not _NEGATION_RE.search(action.value):
        for rx, why in _URGENT_ACTIONS:
            if rx.search(action.value):
                urgent = True
                reasons.append(why)
                break
    if urgent:
        return Urgency("urgent", days, reasons)
    if days is None:
        due = result.get("due_date")
        return Urgency("unknown", None, [f"due date {due.status.value}"])
    if days <= SOON_DAYS:
        return Urgency("soon", days, [f"due in {days} days"])
    return Urgency("normal", days, [f"due in {days} days"])


# ------------------------------------------------------------------ text

_LABELS = {
    "gu": {"urgent": "તાત્કાલિક", "soon": "જલદી", "normal": "સામાન્ય", "unknown": "તારીખ ખબર નથી",
           "days": "{n} દિવસ બાકી", "day": "1 દિવસ બાકી", "today": "આજે છેલ્લો દિવસ", "passed": "તારીખ વીતી ગઈ"},
    "hi": {"urgent": "तुरंत", "soon": "जल्दी", "normal": "सामान्य", "unknown": "तारीख पता नहीं",
           "days": "{n} दिन बाकी", "day": "1 दिन बाकी", "today": "आज आखिरी दिन", "passed": "तारीख निकल गई"},
    "en": {"urgent": "Urgent", "soon": "Soon", "normal": "Normal", "unknown": "Date unknown",
           "days": "{n} days left", "day": "1 day left", "today": "last day today", "passed": "date passed"},
}

_SENTENCES = {
    "gu": {"days": "આ તાત્કાલિક છે: ફક્ત {n} દિવસ બાકી છે.", "day": "આ તાત્કાલિક છે: ફક્ત 1 દિવસ બાકી છે.",
           "today": "આ તાત્કાલિક છે: આજે છેલ્લો દિવસ છે.", "passed": "આ તાત્કાલિક છે: છેલ્લી તારીખ વીતી ગઈ છે.",
           "generic": "આ તાત્કાલિક છે, જલદી ધ્યાન આપો."},
    "hi": {"days": "यह ज़रूरी है: सिर्फ़ {n} दिन बचे हैं।", "day": "यह ज़रूरी है: सिर्फ़ 1 दिन बचा है।",
           "today": "यह ज़रूरी है: आज आखिरी दिन है।", "passed": "यह ज़रूरी है: आखिरी तारीख निकल चुकी है।",
           "generic": "यह ज़रूरी है, जल्दी ध्यान दें।"},
    "en": {"days": "This is urgent: only {n} days are left.", "day": "This is urgent: only 1 day is left.",
           "today": "This is urgent: today is the last day.", "passed": "This is urgent: the last date has already passed.",
           "generic": "This is urgent, please act soon."},
}


def _days_key(days: Optional[int]) -> Optional[str]:
    if days is None:
        return None
    if days < 0:
        return "passed"
    if days == 0:
        return "today"
    return "day" if days == 1 else "days"


def urgency_label(u: Urgency, lang: str) -> str:
    """Short chip text, e.g. 'તાત્કાલિક · 3 દિવસ બાકી', 'Urgent · date passed', 'Urgent' (legal notice, no date)."""
    t = _LABELS[lang]
    head = t[u.level]
    key = _days_key(u.days_left)
    if u.level == "unknown" or key is None:
        return head
    return f"{head} · {t[key].format(n=u.days_left)}"


def urgency_sentence(u: Urgency, lang: str) -> Optional[str]:
    """One sentence that opens the spoken summary of an URGENT document; None otherwise."""
    if u.level != "urgent":
        return None
    t = _SENTENCES[lang]
    key = _days_key(u.days_left)
    if key is None or (key == "days" and u.days_left > URGENT_DAYS):
        return t["generic"]  # urgent because of type/action; the last date is spoken later in the summary
    return t[key].format(n=u.days_left)
