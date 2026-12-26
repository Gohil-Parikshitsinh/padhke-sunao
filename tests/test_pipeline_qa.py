"""Question answering over a DocResult: intents (gu/hi/en + romanized), safe answers, quick replies."""
from datetime import date, timedelta

import pytest

from padhke_sunao.qa import INTENTS, Answer, answer_question, detect_intent, suggested_questions
from padhke_sunao.schema import DocResult, ExtractedField, FieldStatus
from padhke_sunao.templates import T, render_summary

R, U, A = FieldStatus.READ, FieldStatus.UNCLEAR, FieldStatus.ABSENT
TODAY = date(2026, 12, 26)
LANGS = ("gu", "hi", "en")


def make(**over):
    fields = {
        "doc_type": ("electricity_bill", R), "issuer": ("Navjeevan Power Ltd", R), "amount": ("1240.00", R),
        "due_date": ("2027-01-05", R), "action": ("Pay the bill", R), "penalty": ("Late fee Rs 25", R),
    }
    fields.update(over)
    return DocResult("q", {k: ExtractedField(k, v[0], v[1], v[2] if len(v) > 2 else None) for k, v in fields.items()})


# ------------------------------------------------------------------ intent detection

@pytest.mark.parametrize("q,intent", [
    # English
    ("How much do I have to pay?", "amount"), ("What is the amount?", "amount"), ("What is the last date?", "due_date"),
    ("When is it due?", "due_date"), ("What should I do?", "action"), ("Who sent this?", "issuer"),
    ("What is this paper?", "doc_type"), ("Is there a penalty?", "penalty"), ("What if I don't pay?", "penalty"),
    ("Is it urgent?", "urgency"), ("How many days are left?", "urgency"), ("Repeat please", "repeat"),
    ("I need to update KYC, what to do", "action"),
    # Hinglish
    ("kitna bharna hai", "amount"), ("bill kitna hai?", "amount"), ("rakam batao", "amount"),
    ("kab tak bharna hai", "due_date"), ("last date kya hai", "due_date"), ("kya karna hai", "action"),
    ("kisne bheja", "issuer"), ("ye kya hai", "doc_type"), ("jurmana kitna", "penalty"),
    ("nahi bhara to kya hoga", "penalty"), ("kitne din bache", "urgency"), ("phir se batao", "repeat"),
    # Gujlish
    ("ketla rupiya bharvana", "amount"), ("bill ketlu che", "amount"), ("chelli tarikh kai che", "due_date"),
    ("kyare sudhi bharvanu", "due_date"), ("su karvu", "action"), ("shu karvanu che", "action"),
    ("kone moklyu", "issuer"), ("aa su che", "doc_type"), ("dand ketlo", "penalty"), ("ketla divas baki", "urgency"),
    ("fari kaho", "repeat"),
    # Gujarati script
    ("કેટલા પૈસા ભરવાના છે?", "amount"), ("રકમ કેટલી છે?", "amount"), ("છેલ્લી તારીખ કઈ છે?", "due_date"),
    ("ક્યારે ભરવાનું?", "due_date"), ("મારે શું કરવાનું છે?", "action"), ("આ કોણે મોકલ્યું છે?", "issuer"),
    ("આ કયો કાગળ છે?", "doc_type"), ("દંડ કેટલો છે?", "penalty"), ("કેટલા દિવસ બાકી છે?", "urgency"),
    ("ફરી સાંભળો", "repeat"),
    # Hindi
    ("कितने पैसे भरने हैं?", "amount"), ("रकम कितनी है?", "amount"), ("आखिरी तारीख कब है?", "due_date"),
    ("मुझे क्या करना है?", "action"), ("यह किसने भेजा है?", "issuer"), ("यह कौन-सा कागज़ है?", "doc_type"),
    ("जुर्माना कितना है?", "penalty"), ("कितने दिन बचे हैं?", "urgency"), ("फिर से सुनाओ", "repeat"),
])
def test_detect_intent(q, intent):
    assert detect_intent(q) == intent


@pytest.mark.parametrize("q", ["", "   ", "hello", "નમસ્તે", "नमस्ते", "what's the weather"])
def test_detect_intent_unknown(q):
    assert detect_intent(q) is None


def test_intents_constant():
    assert INTENTS == ("amount", "due_date", "action", "issuer", "doc_type", "penalty", "urgency", "repeat")


# ------------------------------------------------------------------ READ answers, every intent x language

EXPECT_READ = {
    "amount": {"gu": "રકમ 1,240 રૂપિયા છે.", "hi": "रकम 1,240 रुपये है।", "en": "The amount is 1,240 rupees."},
    "due_date": {"gu": "છેલ્લી તારીખ 5 જાન્યુઆરી 2027 છે.", "hi": "आखिरी तारीख 5 जनवरी 2027 है।",
                 "en": "The last date is 5 January 2027."},
    "action": {"gu": "તમારે બિલ ભરવાનું છે.", "hi": "आपको बिल भरना है।", "en": "You need to pay the bill."},
    "issuer": {"gu": "આ કાગળ Navjeevan Power Ltd તરફથી આવ્યો છે.", "hi": "यह कागज़ Navjeevan Power Ltd की ओर से आया है।",
               "en": "This paper is from Navjeevan Power Ltd."},
    "doc_type": {"gu": "આ વીજળીનું બિલ છે.", "hi": "यह बिजली का बिल है।", "en": "This is an electricity bill."},
    "penalty": {"gu": "સમયસર ન કરો તો 25 રૂપિયા વધારાનો દંડ લાગી શકે છે.",
                "hi": "समय पर न करने पर 25 रुपये अतिरिक्त जुर्माना लग सकता है।",
                "en": "If you do not act in time, an extra penalty of 25 rupees may be charged."},
    "urgency": {"gu": "આ જલદી કરવાનું છે: 10 દિવસ બાકી છે.",
                "hi": "यह जल्दी करना है: 10 दिन बचे हैं।", "en": "This needs attention soon: 10 days are left."},
}
QUESTIONS = {"amount": "how much", "due_date": "last date", "action": "what to do", "issuer": "who sent",
             "doc_type": "what is this", "penalty": "penalty", "urgency": "how many days", "repeat": "repeat"}


@pytest.mark.parametrize("lang", LANGS)
@pytest.mark.parametrize("intent", [i for i in INTENTS if i != "repeat"])
def test_read_answers(intent, lang):
    a = answer_question(make(), QUESTIONS[intent], lang, today=TODAY)
    assert isinstance(a, Answer) and a.intent == intent and a.status == "read"
    assert a.text == EXPECT_READ[intent][lang]
    assert a.field == ("due_date" if intent == "urgency" else intent)


@pytest.mark.parametrize("lang", LANGS)
def test_repeat_returns_summary(lang):
    r = make(due_date=("2026-12-28", R))
    a = answer_question(r, "repeat", lang, today=TODAY)
    assert a.text == render_summary(r, lang, today=TODAY) and a.status == "read" and a.field is None
    assert answer_question(r, "repeat", lang).text == render_summary(r, lang)


def test_passed_date_answer():
    a = answer_question(make(due_date=("2026-12-01", R, "date has passed")), "kab tak", "en")
    assert a.text == "The last date was 1 December 2026, which has already passed."


# ------------------------------------------------------------------ UNCLEAR never leaks, ABSENT, unknown

LEAKY = {"amount": ("1840.00", ["1840", "1,840"]), "due_date": ("2027-03-09", ["2027", "9 "]),
         "issuer": ("Secret Bank", ["Secret"]), "action": ("Pay the bill", ["Pay", "ભરવાનું", "भरना"]),
         "penalty": ("Late fee Rs 99", ["99"])}


@pytest.mark.parametrize("lang", LANGS)
@pytest.mark.parametrize("name", list(LEAKY))
def test_unclear_never_states_value(name, lang):
    value, needles = LEAKY[name]
    a = answer_question(make(**{name: (value, U, "blurred")}), QUESTIONS[name], lang, today=TODAY)
    assert a.status == "unclear" and a.text == T[lang]["unclear"][name]
    for n in needles + [value]:
        assert n not in a.text


@pytest.mark.parametrize("lang", LANGS)
def test_unnormalized_read_value_treated_as_unclear(lang):
    a = answer_question(make(amount=("Rs 1,2,40", R)), "how much", lang)
    assert a.status == "unclear" and "1,2,40" not in a.text


@pytest.mark.parametrize("lang", LANGS)
@pytest.mark.parametrize("name", ["amount", "due_date", "action", "issuer", "penalty"])
def test_absent(name, lang):
    a = answer_question(make(**{name: (None, A)}), QUESTIONS[name], lang, today=TODAY)
    assert a.status == "absent" and a.field == name
    assert a.text.startswith({"gu": "આ કાગળમાં", "hi": "इस कागज़ में", "en": "The paper does not mention"}[lang])


@pytest.mark.parametrize("lang", LANGS)
def test_unknown_question(lang):
    a = answer_question(make(), "tell me a joke", lang)
    assert a.status == "unknown_question" and a.field is None
    assert {"gu": "રકમ", "hi": "रकम", "en": "amount"}[lang] in a.text


@pytest.mark.parametrize("lang", LANGS)
def test_unidentified_document_reveals_no_values(lang):
    r = make(doc_type=("x", U, "blurred"))
    for q in ("how much", "last date", "who sent", "what is this"):
        a = answer_question(r, q, lang, today=TODAY)
        assert a.status == "unclear" and a.text == T[lang]["unidentified"]
        assert "1,240" not in a.text and "Navjeevan" not in a.text


def test_unsupported_language():
    with pytest.raises(ValueError):
        answer_question(make(), "how much", "ta")


# ------------------------------------------------------------------ urgency intent

def in_days(n):
    return ((TODAY + timedelta(days=n)).isoformat(), R)


@pytest.mark.parametrize("days,status,start", [
    (3, "read", "This is urgent: only 3 days are left."), (7, "read", "This is urgent: only 7 days are left."),
    (8, "read", "This needs attention soon: 8 days"), (30, "read", "This needs attention soon: 30 days"),
    (31, "read", "There is still time: 31 days"), (-2, "read", "This is urgent: the last date has already passed."),
])
def test_urgency_answers(days, status, start):
    a = answer_question(make(due_date=in_days(days)), "is it urgent", "en", today=TODAY)
    assert a.status == status and a.text.startswith(start)


def test_urgency_unclear_absent_no_today_and_legal():
    a = answer_question(make(due_date=("2026-12-27", U)), "is it urgent", "en", today=TODAY)
    assert a.status == "unclear" and "not clear" in a.text and "27" not in a.text
    assert answer_question(make(due_date=(None, A)), "urgent?", "hi", today=TODAY).status == "absent"
    a = answer_question(make(), "kitne din", "hi")
    assert a.status == "unclear" and a.text == "आज की तारीख पता नहीं है, इसलिए कितने दिन बचे हैं, यह नहीं कहा जा सकता।"
    legal = make(doc_type=("legal_notice", R), due_date=(None, A), action=("Reply to the notice", R))
    a = answer_question(legal, "ketla divas", "gu", today=TODAY)
    assert a.status == "read" and a.text.startswith("આ તાત્કાલિક છે")


# ------------------------------------------------------------------ quick replies

@pytest.mark.parametrize("lang", LANGS)
def test_suggested_questions_round_trip(lang):
    qs = suggested_questions(make(), lang)
    assert len(qs) == 3
    assert [detect_intent(q) for q in qs] == ["amount", "due_date", "repeat"]


@pytest.mark.parametrize("lang", LANGS)
def test_suggested_questions_skip_absent_and_unidentified(lang):
    bank = make(doc_type=("bank_letter", R), amount=(None, A), due_date=(None, A))
    assert [detect_intent(q) for q in suggested_questions(bank, lang)] == ["action", "issuer", "repeat"]
    bare = make(amount=(None, A), due_date=(None, A), action=(None, A), issuer=(None, A), penalty=(None, A))
    assert [detect_intent(q) for q in suggested_questions(bare, lang)] == ["doc_type", "issuer", "repeat"]
    unknown = make(doc_type=(None, U))
    assert [detect_intent(q) for q in suggested_questions(unknown, lang)] == ["doc_type", "issuer", "repeat"]
    # an UNCLEAR field is still offered: its answer is the safe "not clear" sentence
    assert detect_intent(suggested_questions(make(amount=("1.00", U)), lang)[0]) == "amount"
