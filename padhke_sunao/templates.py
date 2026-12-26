"""Spoken summaries in Gujarati, Hindi and English. Pure templates, no LLM, deterministic.

Rules:
- READ fields are spoken; ABSENT fields are skipped; every UNCLEAR field gets its own
  "not clear, please get it checked by someone" sentence.
- If the document type is not identified (UNCLEAR or unknown), we say so and ask them to get the paper
  read by someone, and we say nothing else (amounts without context could mislead).
- Free-text fields (action, penalty) are English from the model. Common cases are mapped to fixed native
  phrases via conservative keyword rules; anything else (or anything with a negation) is spoken as-is.
"""
from __future__ import annotations

import re
from datetime import date
from typing import Optional

from padhke_sunao.rules import DATE_PASSED_REASON
from padhke_sunao.schema import DocResult, DocType, FieldStatus
from padhke_sunao.urgency import assess_urgency, urgency_sentence

LANGS = ("gu", "hi", "en")

MONTHS = {
    "gu": ["જાન્યુઆરી", "ફેબ્રુઆરી", "માર્ચ", "એપ્રિલ", "મે", "જૂન", "જુલાઈ", "ઓગસ્ટ", "સપ્ટેમ્બર", "ઓક્ટોબર", "નવેમ્બર", "ડિસેમ્બર"],
    "hi": ["जनवरी", "फ़रवरी", "मार्च", "अप्रैल", "मई", "जून", "जुलाई", "अगस्त", "सितंबर", "अक्टूबर", "नवंबर", "दिसंबर"],
    "en": ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October",
           "November", "December"],
}

DOC_NAMES = {
    "gu": {"electricity_bill": "વીજળીનું બિલ", "bank_letter": "બેંકનો પત્ર",
           "scheme_notice": "સરકારી યોજનાની સૂચના", "legal_notice": "કાનૂની નોટિસ"},
    "hi": {"electricity_bill": "बिजली का बिल", "bank_letter": "बैंक का पत्र",
           "scheme_notice": "सरकारी योजना की सूचना", "legal_notice": "कानूनी नोटिस"},
    "en": {"electricity_bill": "an electricity bill", "bank_letter": "a bank letter",
           "scheme_notice": "a government scheme notice", "legal_notice": "a legal notice"},
}

T = {
    "gu": {
        "doc_issuer": "આ {issuer} તરફથી આવેલ {doc} છે.",
        "doc": "આ {doc} છે.",
        "amount": "રકમ {amount} છે.",
        "date": "છેલ્લી તારીખ {date} છે.",
        "amount_date": "રકમ {amount} છે અને છેલ્લી તારીખ {date} છે.",
        "date_passed": "છેલ્લી તારીખ {date} હતી, જે વીતી ગઈ છે.",
        "amount_date_passed": "રકમ {amount} છે. છેલ્લી તારીખ {date} હતી, જે વીતી ગઈ છે.",
        "action_mapped": "તમારે {action}.",
        "action_raw": "કરવાનું કામ: {action}.",
        "penalty_mapped": "સમયસર ન કરો તો {penalty}.",
        "penalty_raw": "સમયસર ન કરો તો: {penalty}.",
        "rupees": "{r} રૂપિયા", "rupees_paise": "{r} રૂપિયા {p} પૈસા", "and": " અને ",
        "unclear": {
            "issuer": "કોણે મોકલ્યું છે તે સ્પષ્ટ વંચાતું નથી, કૃપા કરીને કોઈની પાસે તપાસ કરાવી લો.",
            "amount": "રકમ સ્પષ્ટ વંચાતી નથી, કૃપા કરીને કોઈની પાસે તપાસ કરાવી લો.",
            "due_date": "છેલ્લી તારીખ સ્પષ્ટ વંચાતી નથી, કૃપા કરીને કોઈની પાસે તપાસ કરાવી લો.",
            "action": "શું કરવાનું છે તે સ્પષ્ટ વંચાતું નથી, કૃપા કરીને કોઈની પાસે તપાસ કરાવી લો.",
            "penalty": "દંડ વિશેની વિગત સ્પષ્ટ વંચાતી નથી, કૃપા કરીને કોઈની પાસે તપાસ કરાવી લો.",
        },
        "unidentified": "આ કયો કાગળ છે તે ઓળખી શકાયું નથી. કૃપા કરીને આ કાગળ કોઈની પાસે વંચાવી લો.",
    },
    "hi": {
        "doc_issuer": "यह {issuer} की ओर से {doc} है।",
        "doc": "यह {doc} है।",
        "amount": "रकम {amount} है।",
        "date": "आखिरी तारीख {date} है।",
        "amount_date": "रकम {amount} है और आखिरी तारीख {date} है।",
        "date_passed": "आखिरी तारीख {date} थी, जो निकल चुकी है।",
        "amount_date_passed": "रकम {amount} है। आखिरी तारीख {date} थी, जो निकल चुकी है।",
        "action_mapped": "आपको {action}।",
        "action_raw": "करने का काम: {action}।",
        "penalty_mapped": "समय पर न करने पर {penalty}।",
        "penalty_raw": "समय पर न करने पर: {penalty}।",
        "rupees": "{r} रुपये", "rupees_paise": "{r} रुपये {p} पैसे", "and": " और ",
        "unclear": {
            "issuer": "किसने भेजा है, यह साफ़ पढ़ा नहीं जा सका, कृपया किसी से जाँच करवा लें।",
            "amount": "रकम साफ़ पढ़ी नहीं जा सकी, कृपया किसी से जाँच करवा लें।",
            "due_date": "आखिरी तारीख साफ़ पढ़ी नहीं जा सकी, कृपया किसी से जाँच करवा लें।",
            "action": "क्या करना है, यह साफ़ पढ़ा नहीं जा सका, कृपया किसी से जाँच करवा लें।",
            "penalty": "जुर्माने की जानकारी साफ़ पढ़ी नहीं जा सकी, कृपया किसी से जाँच करवा लें।",
        },
        "unidentified": "यह कौन-सा कागज़ है, यह पहचाना नहीं जा सका। कृपया इसे किसी से पढ़वा लें।",
    },
    "en": {
        "doc_issuer": "This is {doc} from {issuer}.",
        "doc": "This is {doc}.",
        "amount": "The amount is {amount}.",
        "date": "The last date is {date}.",
        "amount_date": "The amount is {amount} and the last date is {date}.",
        "date_passed": "The last date was {date}, which has already passed.",
        "amount_date_passed": "The amount is {amount}. The last date was {date}, which has already passed.",
        "action_mapped": "You need to {action}.",
        "action_raw": "What to do: {action}.",
        "penalty_mapped": "If you do not act in time, {penalty}.",
        "penalty_raw": "If you do not act in time: {penalty}.",
        "rupees": "{r} rupees", "rupees_paise": "{r} rupees {p} paise", "and": " and ",
        "unclear": {
            "issuer": "Who sent it is not clear, please get it checked by someone.",
            "amount": "The amount is not clear, please get it checked by someone.",
            "due_date": "The last date is not clear, please get it checked by someone.",
            "action": "What you need to do is not clear, please get it checked by someone.",
            "penalty": "The penalty details are not clear, please get them checked by someone.",
        },
        "unidentified": "This document could not be identified. Please get it read by someone.",
    },
}

# ---- conservative keyword mapping of free-text action / penalty to fixed native phrases
_NEGATION_RE = re.compile(r"\b(not|no|never|don'?t|do not|without|avoid|ignore)\b", re.I)

# (pattern, key) checked in order; first match wins
_ACTION_RULES = [
    (re.compile(r"\b(appear|hearing|court)\b", re.I), "appear_court"),
    (re.compile(r"\b(reply|respond|response)\b", re.I), "reply"),
    (re.compile(r"\bkyc\b", re.I), "kyc"),
    (re.compile(r"\bpay\b|\bpayment\b", re.I), "pay"),
    (re.compile(r"\b(submit|apply|application|documents?|form)\b", re.I), "submit"),
]
ACTION_PHRASES = {
    "gu": {"appear_court": "કોર્ટમાં હાજર થવાનું છે", "reply": "આ નોટિસનો જવાબ આપવાનો છે",
           "kyc": "બેંકમાં KYC ના કાગળો જમા કરાવવાના છે", "pay_bill": "બિલ ભરવાનું છે",
           "pay": "પૈસા ભરવાના છે", "submit": "ફોર્મ અને જરૂરી કાગળો જમા કરાવવાના છે"},
    "hi": {"appear_court": "अदालत में हाज़िर होना है", "reply": "इस नोटिस का जवाब देना है",
           "kyc": "बैंक में KYC के कागज़ जमा करने हैं", "pay_bill": "बिल भरना है",
           "pay": "पैसे जमा करने हैं", "submit": "फ़ॉर्म और ज़रूरी कागज़ जमा करने हैं"},
    "en": {"appear_court": "appear in court", "reply": "reply to this notice",
           "kyc": "submit your KYC documents to the bank", "pay_bill": "pay the bill",
           "pay": "make the payment", "submit": "submit the form and required documents"},
}

_PENALTY_RULES = [
    (re.compile(r"disconnect|cut off|supply.*(stop|cut)", re.I), "disconnect"),
    (re.compile(r"freez|block|suspend|frozen", re.I), "freeze"),
    (re.compile(r"legal action|legal proceeding|proceedings|ex[- ]parte|warrant|prosecut|\bsuit\b", re.I), "legal"),
    (re.compile(r"benefit|cancel|subsidy", re.I), "benefit"),
    (re.compile(r"late fee|late payment|surcharge|penalty|\bfine\b|\binterest\b", re.I), "late_fee"),
]
PENALTY_PHRASES = {
    "gu": {"disconnect": "વીજળીનું કનેક્શન કપાઈ શકે છે", "freeze": "તમારું ખાતું બંધ થઈ શકે છે",
           "legal": "તમારી સામે કાનૂની કાર્યવાહી થઈ શકે છે", "benefit": "યોજનાનો લાભ બંધ થઈ શકે છે",
           "late_fee": "વધારાનો દંડ લાગી શકે છે", "late_fee_amt": "{amount} વધારાનો દંડ લાગી શકે છે"},
    "hi": {"disconnect": "बिजली का कनेक्शन कट सकता है", "freeze": "आपका खाता बंद हो सकता है",
           "legal": "आपके खिलाफ़ कानूनी कार्रवाई हो सकती है", "benefit": "योजना का लाभ बंद हो सकता है",
           "late_fee": "अतिरिक्त जुर्माना लग सकता है", "late_fee_amt": "{amount} अतिरिक्त जुर्माना लग सकता है"},
    "en": {"disconnect": "your electricity connection may be cut", "freeze": "your account may be frozen",
           "legal": "legal action may be taken against you", "benefit": "the scheme benefit may be stopped",
           "late_fee": "an extra penalty may be charged", "late_fee_amt": "an extra penalty of {amount} may be charged"},
}
_PENALTY_AMOUNT_RE = re.compile(r"(?:rs\.?|₹|inr)\s*([\d,]+(?:\.\d{1,2})?)", re.I)


def _indian_group(n: int) -> str:
    s = str(n)
    if len(s) <= 3:
        return s
    head, tail = s[:-3], s[-3:]
    parts = []
    while len(head) > 2:
        parts.insert(0, head[-2:])
        head = head[:-2]
    if head:
        parts.insert(0, head)
    return ",".join(parts + [tail])


def speak_amount(value: str, lang: str) -> str:
    """'124000.50' -> '1,24,000 રૂપિયા 50 પૈસા'."""
    rupees, _, paise = value.partition(".")
    r = _indian_group(int(rupees))
    p = int(paise or 0)
    t = T[lang]
    return t["rupees_paise"].format(r=r, p=p) if p else t["rupees"].format(r=r)


def speak_date(value: str, lang: str) -> str:
    """'2027-01-05' -> '5 જાન્યુઆરી 2027' (day + native month name + year)."""
    d = date.fromisoformat(value)
    return f"{d.day} {MONTHS[lang][d.month - 1]} {d.year}"


def _map_action(text: str, doc_type: str) -> Optional[str]:
    if _NEGATION_RE.search(text):
        return None
    for rx, key in _ACTION_RULES:
        if rx.search(text):
            if key == "pay" and doc_type == DocType.ELECTRICITY_BILL.value:
                return "pay_bill"
            return key
    return None


def _penalty_phrase(text: str, lang: str) -> Optional[str]:
    if _NEGATION_RE.search(text):
        return None
    keys = [key for rx, key in _PENALTY_RULES if rx.search(text)]
    if not keys:
        return None
    phrases = PENALTY_PHRASES[lang]
    out = []
    for key in dict.fromkeys(keys):
        if key == "late_fee":
            amts = _PENALTY_AMOUNT_RE.findall(text)
            if len(amts) == 1:
                from padhke_sunao.parser import normalize_amount  # local import keeps module deps light
                norm = normalize_amount(amts[0])
                if norm and float(norm) > 0:
                    out.append(phrases["late_fee_amt"].format(amount=speak_amount(norm, lang)))
                    continue
        out.append(phrases[key])
    return T[lang]["and"].join(out)


def _safe(fn, f, lang: str) -> Optional[str]:
    """Speak a READ amount/date; a value that is not in normalized form is never spoken (treated as unclear)."""
    if f.status is not FieldStatus.READ:
        return None
    try:
        return fn(f.value, lang)
    except (ValueError, TypeError, AttributeError):
        return None


def render_summary(result: DocResult, lang: str, *, today: Optional[date] = None) -> str:
    """Spoken summary. With `today`, an URGENT document starts with one urgency sentence (padhke_sunao.urgency)."""
    if lang not in T:
        raise ValueError(f"unsupported language {lang!r}; expected one of {LANGS}")
    t = T[lang]
    dt = result.get("doc_type")
    if dt.status is not FieldStatus.READ or dt.value not in DOC_NAMES[lang]:
        return t["unidentified"]
    doc_type = dt.value
    sentences: list[str] = []
    unclear: list[str] = []
    if today is not None:
        opener = urgency_sentence(assess_urgency(result, today), lang)
        if opener:
            sentences.append(opener)

    issuer = result.get("issuer")
    if issuer.status is FieldStatus.READ and issuer.value:
        sentences.append(t["doc_issuer"].format(doc=DOC_NAMES[lang][doc_type], issuer=issuer.value.strip()))
    else:
        sentences.append(t["doc"].format(doc=DOC_NAMES[lang][doc_type]))

    amt, due = result.get("amount"), result.get("due_date")
    amount_s = _safe(speak_amount, amt, lang)
    date_s = _safe(speak_date, due, lang)
    passed = due.status is FieldStatus.READ and due.reason == DATE_PASSED_REASON
    if amount_s and date_s:
        sentences.append(t["amount_date_passed" if passed else "amount_date"].format(amount=amount_s, date=date_s))
    elif amount_s:
        sentences.append(t["amount"].format(amount=amount_s))
    elif date_s:
        sentences.append(t["date_passed" if passed else "date"].format(date=date_s))

    action = result.get("action")
    if action.status is FieldStatus.READ and action.value:
        key = _map_action(action.value, doc_type)
        if key:
            sentences.append(t["action_mapped"].format(action=ACTION_PHRASES[lang][key]))
        else:
            sentences.append(t["action_raw"].format(action=action.value.strip().rstrip(".")))

    pen = result.get("penalty")
    if pen.status is FieldStatus.READ and pen.value:
        phrase = _penalty_phrase(pen.value, lang)
        if phrase:
            sentences.append(t["penalty_mapped"].format(penalty=phrase))
        else:
            sentences.append(t["penalty_raw"].format(penalty=pen.value.strip().rstrip(".")))

    for name in ("issuer", "amount", "due_date", "action", "penalty"):
        f = result.get(name)
        bad_read = name in ("amount", "due_date") and f.status is FieldStatus.READ and \
            (amount_s if name == "amount" else date_s) is None
        if f.status is FieldStatus.UNCLEAR or bad_read:
            unclear.append(t["unclear"][name])
    return " ".join(sentences + unclear)
