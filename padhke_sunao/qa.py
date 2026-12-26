"""Ask a question about the paper ("how much?", "કેટલા પૈસા?", "kab tak?") and get a short, safe answer. No LLM.

Answers come only from the DocResult. A READ field is spoken; an UNCLEAR field is NEVER spoken: the answer says
it is not clear and to show the paper to someone; an ABSENT field: the paper does not mention it. If the document
itself could not be identified, field questions get the same "get it read by someone" answer as the summary.
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import date
from typing import Optional

from padhke_sunao.schema import DocResult, FieldStatus
from padhke_sunao.templates import (
    ACTION_PHRASES,
    DATE_PASSED_REASON,
    DOC_NAMES,
    T,
    _map_action,
    _penalty_phrase,
    _safe,
    render_summary,
    speak_amount,
    speak_date,
)
from padhke_sunao.urgency import assess_urgency, urgency_sentence

INTENTS = ("amount", "due_date", "action", "issuer", "doc_type", "penalty", "urgency", "repeat")
STATUSES = ("read", "unclear", "absent", "unknown_question")


@dataclass
class Answer:
    text: str
    intent: str
    field: Optional[str]
    status: str


# ------------------------------------------------------------------ intent detection
# Concept patterns per intent. Latin (English / Hinglish / Gujlish) uses word boundaries so substrings of other
# words never match ("update" is not "date"); Indic-script patterns are regexes WITHOUT \b (combining vowel signs
# break \b in Indic scripts). Checked in _ORDER; the first intent that matches wins, so specific intents come before
# general ones (e.g. "what if I miss the date" is a penalty question, "kitne din" is urgency, not amount).

# document nouns used by issuer/doc_type patterns
_DOC_N = r"(?:paper|letter|document|notice|bill|kagaz|kagaj|kaagaz|kagad|kagal|patra|chitthi|chithi|dastavej|patrak)"
_DOC_N_HI = r"(?:कागज़|कागज|काग़ज़|पत्र|चिट्ठी|चिठ्ठी|दस्तावेज़|दस्तावेज|नोटिस|बिल|लेटर)"
_DOC_N_GU = r"(?:કાગળ|પત્ર|દસ્તાવેજ|નોટિસ|બિલ|કાગળિયું|લેટર)"
_ORG = r"(?:office|offis|daftar|dafter|department|vibhag|bank|company|court|authority|board|sarkar|branch)"
_ORG_HI = r"(?:दफ्तर|दफ़्तर|ऑफिस|ऑफ़िस|विभाग|बैंक|कंपनी|अदालत|कोर्ट|सरकार|शाखा)"
_ORG_GU = r"(?:ઓફિસ|ઑફિસ|કચેરી|વિભાગ|બેંક|બેન્ક|કંપની|કોર્ટ|અદાલત|સરકાર|શાખા)"

_LATIN = {
    "repeat": r"repeat|again|once more|one more time|read (it )?(out|again)|say (it )?again|phir se|fir se|phirse|"
              r"firse|phir sunao|fir sunao|ek (baar|bar|vaar|var) (aur|phir|fir|fari)|dobara|dubara|fari|farithi|"
              r"pharithi|fari sambhlav|fari sambhalo|padh ?ke sunao|padhkar sunao|vanchi sambhlavo|summary|"
              r"pura batao|badhu kaho",
    "urgency": r"urgent|urgency|how many days|days left|how much time|how long (do|have|will)|time (left|baki|bacha)|"
               r"act quickly|quickly|hurry|asap|kitne din|kitna time|kitna samay|kitna waqt|samay (baki|bacha)|ketla divas|"
               r"ketla din|ketlo samay|ketlo time|keti vaar|jaldi|jaldi hai|zaruri|jaruri|tatkal|important",
    "penalty": r"penalty|penalties|(late|any|a|the|what|how much|kitna|ketlo) fine|"
               r"fines?( amount| kitna| kitni| ketlo| ketlu| lag\w*| for| of| charged)|late fee|late charge|surcharge|jurmana|jurmaana|dand|dund|"
               r"what if|what happens if|if i (miss|don'?t|do not|fail|pay late|am late)|miss(ed)? the (date|deadline)|"
               r"late (ho|hua|hue|hoga|hogi|thay|thai|thase|thashe|thayu)|der (ho|hui|hua)|"
               r"na bhar(u|un|e|vu|iye)? to|nahi bhar(a|e|u|i)? to|nahi kiya to|na karu to|kya hoga|kya hogi|"
               r"shu thashe|shu thase|shu thay|su thay|su thase|su thashe|consequence|consequences",
    "due_date": r"last date|due date|deadline|when|by when|till when|by what date|which date|kab|kab tak|"
                r"kab se pehle|kis (din|tarikh)|tarikh|tareekh|tarik|chelli tarikh|chheli tarikh|chelli tarik|"
                r"chhelli|kyare|kyare sudhi|kya sudhi|kyan sudhi|date",
    "amount": r"amount|how much|kitna|kitni|kitne|kitne paise|kitna paisa|ketla|ketlu|ketli|ketla rupiya|rakam|"
              r"raqam|paisa|paise|rupees?|rupiya|rupaye|total|bill kitna|bill ketlu",
    "action": r"what (should|do|must|shall|can) (i|we) do|what (do|should) i need to do|(need|have|got|supposed) to do|"
              r"what to do|what do i do|what next|next step|steps?|action|kya karna|kya karu|kya karun|kya kare|"
              r"karna chahiye|karvai|kadam|su karvu|shu karvu|su karvanu|shu karvanu|su karu|shu karu|"
              r"karvanu shu|shu pagla|pagla",
    "issuer": r"who sent|who has sent|who (has )?issued|who (wrote|is (this|it)( \w+)? from|is (this|it) from)|"
              r"from whom|whom is (this|it) from|sender|issued by|sent by|(which|what) " + _ORG + r"|"
              r"kisne|kisne bheja|kaun bheja|kisne bheji|kiski|kiska|kis(ka|ki)? " + _ORG + r"|kahan se|kaha se|"
              r"kone moklyu|kone moklyo|kone mokli|kon moklyu|kono|koni|konu|kona taraf|kai " + _ORG + r"|"
              r"kaya " + _ORG + r"|kya ?thi aavy|kyathi|which company|kaun si company",
    "doc_type": r"what is this|what's this|what is it|what (paper|document|letter|notice)|"
                r"(which|what) (kind|sort|type) of|which (paper|document|letter|notice)|what kind|"
                r"(ye|yeh|yah|aa|this) " + _DOC_N + r" (kya|shu|su) (hai|che|chhe)|"
                r"(kya|shu|su) (hai|che|chhe) (ye|yeh)|(ye|yeh) (kya|kaisa) hai|"
                r"kaun ?sa " + _DOC_N + r"|kaun sa|kis (cheez|chiz|tarah|prakar) ka|kaisa " + _DOC_N + r"|"
                r"(kayo|kayu|kevo|kevu|kai jatno|kaya prakar) " + _DOC_N + r"?|aa (su|shu) (che|chhe)|su kagal|type",
}
# Indic-script regexes (no \b)
_INDIC = {
    "repeat": r"ફરી|ફરીથી|એક વાર (ફરી|વધુ)|વાંચી સંભળાવો|फिर से|दोबारा|दुबारा|फिर सुनाओ|फिर बताओ|एक बार (और|फिर)|"
              r"पढ़कर सुनाओ|पढ़ के सुनाओ|दोहराओ|दोहराइए",
    "urgency": r"કેટલા દિવસ|કેટલો સમય|સમય બાકી|તાત્કાલિક|જલદી|જલ્દી|ઝડપથી|कितने दिन|कितना समय|कितना वक़्त|कितना वक्त|"
               r"समय बचा|तुरंत|ज़रूरी|जरूरी|जल्दी",
    "penalty": r"દંડ|ન ભરું તો|ન ભરીએ તો|ન કરું તો|મોડું થાય|તો શું થાય|તો શું થશે|જતી રહે તો|"
               r"जुर्माना|दंड|पेनल्टी|नहीं भरा तो|नहीं भरें तो|नहीं किया तो|न भरें तो|न भरूँ तो|न भरूं तो|"
               r"देर हो|तो क्या होगा|निकल गई तो",
    "due_date": r"તારીખ|ક્યારે|છેલ્લી|કયા દિવસ|ક્યાં સુધી|तारीख|तारीख़|कब|अंतिम|आखिरी|आख़िरी|ड्यू डेट|डेट|किस दिन",
    "amount": r"કેટલા|કેટલું|કેટલી|રકમ|પૈસા|રૂપિયા|ચૂકવ|बिल कितना|कितना|कितने|कितनी|रकम|पैसे|पैसा|रुपये|रुपए|भुगतान",
    "action": r"શું કરવું|શું કરવાનું|શું કરું|શું કરીએ|પગલું|પગલાં|क्या करना|क्या करूँ|क्या करूं|क्या करें|"
              r"करना चाहिए|कार्रवाई|कार्यवाही|कदम",
    "issuer": r"કોણે|મોકલ્યું|મોકલ્યો|મોકલી|કોના તરફથી|કોનો|કોની|કોનું|ક્યાંથી|(કઈ|કયા|કયી) " + _ORG_GU + r"|"
              r"किसने|भेजा|भेजी|किसकी तरफ़|किसकी तरफ|किसकी है|किसका है|किस का है|कहाँ से|कहां से|"
              r"किस " + _ORG_HI,
    "doc_type": r"આ શું છે|કયો કાગળ|શેનો કાગળ|કાગળ શું|(કયો|કયું|કયા|કેવો|કેવું|કેવા) (પ્રકાર|" + _DOC_N_GU + r")|"
                r"આ " + _DOC_N_GU + r" શું છે|यह क्या है|ये क्या है|(यह|ये) " + _DOC_N_HI + r" क्या है|"
                r"कौन[- ]सा|किस तरह का|किस प्रकार का|किस चीज़ का|किस चीज का|किस बारे में",
}
_LATIN_RX = {k: re.compile(r"\b(?:" + v + r")\b", re.I) for k, v in _LATIN.items()}
_INDIC_RX = {k: re.compile(v) for k, v in _INDIC.items()}
_ORDER = ("repeat", "urgency", "penalty", "due_date", "amount", "action", "issuer", "doc_type")


def detect_intent(question: str) -> Optional[str]:
    """Map a question (gu / hi / en / romanized) to one of INTENTS, or None if not understood."""
    if not question or not question.strip():
        return None
    q = " ".join(question.strip().lower().split())
    for intent in _ORDER:
        if _INDIC_RX[intent].search(q) or _LATIN_RX[intent].search(q):
            return intent
    return None


# ------------------------------------------------------------------ answer text

_Q = {
    "gu": {
        "amount": "રકમ {v} છે.",
        "issuer": "આ કાગળ {v} તરફથી આવ્યો છે.",
        "absent": "આ કાગળમાં {thing} વિશે કંઈ લખ્યું નથી.",
        "things": {"amount": "રકમ", "due_date": "છેલ્લી તારીખ", "action": "કરવાના કામ", "issuer": "મોકલનાર",
                   "penalty": "દંડ"},
        "unknown": "તમે રકમ, છેલ્લી તારીખ, શું કરવું અથવા કોણે મોકલ્યું તે પૂછી શકો છો.",
        "soon": "આ જલદી કરવાનું છે: {n} દિવસ બાકી છે.",
        "normal": "હજી સમય છે: {n} દિવસ બાકી છે.",
        "urgency_unclear": "છેલ્લી તારીખ સ્પષ્ટ નથી, એટલે કેટલું તાત્કાલિક છે તે કહી શકાય નહીં. કૃપા કરીને કોઈને બતાવો.",
        "urgency_absent": "આ કાગળમાં છેલ્લી તારીખ લખી નથી.",
        "no_today": "આજની તારીખ ખબર ન હોવાથી કેટલા દિવસ બાકી છે તે કહી શકાય નહીં.",
        "q": {"amount": "કેટલા પૈસા ભરવાના છે?", "due_date": "છેલ્લી તારીખ કઈ છે?", "action": "મારે શું કરવાનું છે?",
              "issuer": "આ કોણે મોકલ્યું છે?", "doc_type": "આ કયો કાગળ છે?", "penalty": "ન ભરું તો દંડ શું છે?",
              "urgency": "કેટલા દિવસ બાકી છે?", "repeat": "ફરી સાંભળો"},
    },
    "hi": {
        "amount": "रकम {v} है।",
        "issuer": "यह कागज़ {v} की ओर से आया है।",
        "absent": "इस कागज़ में {thing} के बारे में कुछ नहीं लिखा है।",
        "things": {"amount": "रकम", "due_date": "आखिरी तारीख", "action": "करने वाले काम", "issuer": "भेजने वाले",
                   "penalty": "जुर्माने"},
        "unknown": "आप रकम, आखिरी तारीख, क्या करना है या किसने भेजा, यह पूछ सकते हैं।",
        "soon": "यह जल्दी करना है: {n} दिन बचे हैं।",
        "normal": "अभी समय है: {n} दिन बचे हैं।",
        "urgency_unclear": "आखिरी तारीख साफ़ नहीं है, इसलिए यह कितना ज़रूरी है, यह नहीं कहा जा सकता। कृपया किसी को दिखा दें।",
        "urgency_absent": "इस कागज़ में आखिरी तारीख नहीं लिखी है।",
        "no_today": "आज की तारीख पता नहीं है, इसलिए कितने दिन बचे हैं, यह नहीं कहा जा सकता।",
        "q": {"amount": "कितने पैसे भरने हैं?", "due_date": "आखिरी तारीख कब है?", "action": "मुझे क्या करना है?",
              "issuer": "यह किसने भेजा है?", "doc_type": "यह कौन-सा कागज़ है?", "penalty": "नहीं भरा तो जुर्माना क्या है?",
              "urgency": "कितने दिन बचे हैं?", "repeat": "फिर से सुनाओ"},
    },
    "en": {
        "amount": "The amount is {v}.",
        "issuer": "This paper is from {v}.",
        "absent": "The paper does not mention {thing}.",
        "things": {"amount": "an amount", "due_date": "a last date", "action": "anything you need to do",
                   "issuer": "who sent it", "penalty": "any penalty"},
        "unknown": "I can tell you the amount, the last date, what to do, or who sent it.",
        "soon": "This needs attention soon: {n} days are left.",
        "normal": "There is still time: {n} days are left.",
        "urgency_unclear": "The last date is not clear, so I cannot say how urgent this is. Please show it to someone.",
        "urgency_absent": "The paper does not mention a last date.",
        "no_today": "I cannot judge the date right now, so I cannot say how many days are left.",
        "q": {"amount": "How much is the amount?", "due_date": "What is the last date?", "action": "What should I do?",
              "issuer": "Who sent this?", "doc_type": "What is this paper?", "penalty": "What if I don't pay?",
              "urgency": "How many days are left?", "repeat": "Repeat"},
    },
}


def _identified(result: DocResult) -> Optional[str]:
    dt = result.get("doc_type")
    return dt.value if dt.status is FieldStatus.READ and dt.value in DOC_NAMES["en"] else None


def _read_sentence(name: str, result: DocResult, doc_type: str, lang: str) -> Optional[str]:
    """Sentence for a READ field, or None if its value cannot be spoken safely (-> treated as unclear)."""
    t, f = T[lang], result.get(name)
    value = (f.value or "").strip()
    if not value:
        return None
    if name == "amount":
        s = _safe(speak_amount, f, lang)
        return _Q[lang]["amount"].format(v=s) if s else None
    if name == "due_date":
        s = _safe(speak_date, f, lang)
        if not s:
            return None
        return t["date_passed" if f.reason == DATE_PASSED_REASON else "date"].format(date=s)
    if name == "issuer":
        return _Q[lang]["issuer"].format(v=value)
    if name == "action":
        key = _map_action(value, doc_type)
        if key:
            return t["action_mapped"].format(action=ACTION_PHRASES[lang][key])
        return t["action_raw"].format(action=value.rstrip("."))
    if name == "penalty":
        phrase = _penalty_phrase(value, lang)
        if phrase:
            return t["penalty_mapped"].format(penalty=phrase)
        return t["penalty_raw"].format(penalty=value.rstrip("."))
    return None


def _field_answer(name: str, result: DocResult, lang: str) -> Answer:
    t = T[lang]
    doc_type = _identified(result)
    if name == "doc_type":
        if doc_type:
            return Answer(t["doc"].format(doc=DOC_NAMES[lang][doc_type]), "doc_type", "doc_type", "read")
        return Answer(t["unidentified"], "doc_type", "doc_type", "unclear")
    if not doc_type:  # same rule as the summary: no values from an unidentified paper
        return Answer(t["unidentified"], name, name, "unclear")
    f = result.get(name)
    if f.status is FieldStatus.ABSENT:
        return Answer(_Q[lang]["absent"].format(thing=_Q[lang]["things"][name]), name, name, "absent")
    if f.status is FieldStatus.READ:
        s = _read_sentence(name, result, doc_type, lang)
        if s:
            return Answer(s, name, name, "read")
    return Answer(t["unclear"][name], name, name, "unclear")  # never the value


def _urgency_answer(result: DocResult, lang: str, today: Optional[date]) -> Answer:
    q = _Q[lang]
    if today is None:
        return Answer(q["no_today"], "urgency", "due_date", "unclear")
    if not _identified(result):
        return Answer(T[lang]["unidentified"], "urgency", "due_date", "unclear")
    u = assess_urgency(result, today)
    if u.level == "urgent":
        return Answer(urgency_sentence(u, lang), "urgency", "due_date", "read")
    if u.level in ("soon", "normal"):
        return Answer(q[u.level].format(n=u.days_left), "urgency", "due_date", "read")
    if result.get("due_date").status is FieldStatus.ABSENT:
        return Answer(q["urgency_absent"], "urgency", "due_date", "absent")
    return Answer(q["urgency_unclear"], "urgency", "due_date", "unclear")


def answer_question(result: DocResult, question: str, lang: str, today: Optional[date] = None) -> Answer:
    if lang not in _Q:
        raise ValueError(f"unsupported language {lang!r}")
    intent = detect_intent(question)
    if intent is None:
        return Answer(_Q[lang]["unknown"], "unknown", None, "unknown_question")
    if intent == "repeat":
        return Answer(render_summary(result, lang, today=today), "repeat", None, "read")
    if intent == "urgency":
        return _urgency_answer(result, lang, today)
    return _field_answer(intent, result, lang)


def suggested_questions(result: DocResult, lang: str) -> list[str]:
    """3 short quick replies for this document: up to 2 field questions that apply here, then 'repeat'.

    Any of them is safe to ask (UNCLEAR answers never reveal a value); fields the paper does not have are skipped.
    """
    q = _Q[lang]["q"]
    if not _identified(result):
        return [q["doc_type"], q["issuer"], q["repeat"]]
    picks = [n for n in ("amount", "due_date", "action", "issuer", "penalty")
             if result.get(n).status is not FieldStatus.ABSENT][:2]
    for fallback in ("doc_type", "issuer"):
        if len(picks) < 2 and fallback not in picks:
            picks.append(fallback)
    return [q[n] for n in picks] + [q["repeat"]]
