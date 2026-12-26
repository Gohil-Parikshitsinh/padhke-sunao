"""Intent detection quality: TL-2's committed question set (>= 95%) and 30 held-out phrasings (>= 90%).

The held-out phrasings were written by TL-1 independently of data/testset/questions.jsonl and are NOT used to
tune patterns; one known miss is left in on purpose so this stays an honest generalisation check.
"""
import json
from collections import Counter
from pathlib import Path

import pytest

from padhke_sunao.qa import detect_intent

QUESTIONS = Path(__file__).resolve().parent.parent / "data" / "testset" / "questions.jsonl"

HELD_OUT = [
    ("Who is it from?", "issuer"), ("Which department sent me this?", "issuer"),
    ("What sort of paper is this?", "doc_type"), ("What's the due amount?", "amount"),
    ("By what date must I pay?", "due_date"), ("What steps do I need to take?", "action"),
    ("What happens if I pay late?", "penalty"), ("How long do I have?", "urgency"),
    ("Please read it out once more", "repeat"), ("Is there any late fine?", "penalty"),
    ("यह पत्र किसने भेजा?", "issuer"), ("यह किस विभाग का पत्र है?", "issuer"),
    ("ये किस चीज़ का कागज़ है?", "doc_type"), ("बिल कितने का है?", "amount"),
    ("पैसे कब तक जमा करने हैं?", "due_date"), ("अब मुझे क्या करना चाहिए?", "action"),
    ("देर हो गई तो क्या होगा?", "penalty"), ("कितना समय बचा है?", "urgency"),
    ("ye letter kahan se aaya hai?", "issuer"), ("kitne rupaye jama karne hain?", "amount"),
    ("mujhe ab kya karna chahiye?", "action"), ("ek baar phir sunao", "repeat"),
    ("આ નોટિસ કોણે મોકલી છે?", "issuer"), ("આ કેવા પ્રકારનો કાગળ છે?", "doc_type"),
    ("કેટલા રૂપિયા ભરવાના?", "amount"), ("મોડું થાય તો શું થશે?", "penalty"),
    ("કેટલા સમયમાં કરવાનું છે?", "urgency"),
    ("aa kagal kyathi aavyo che?", "issuer"), ("aa kevo kagal che?", "doc_type"),
    ("mare have shu karvanu che?", "action"),
]

NOT_QUESTIONS = ["hello", "thank you", "who are you?", "what time is it?", "good morning", "quick question",
                 "update my phone", "I am fine thanks", "the weather today", "નમસ્તે", "धन्यवाद", "shukriya",
                 "kem cho", "ok"]


def test_committed_question_set_accuracy():
    rows = [json.loads(l) for l in QUESTIONS.read_text(encoding="utf-8").splitlines() if l.strip()]
    misses = Counter((r["intent"], r["lang"]) for r in rows if detect_intent(r["text"]) not in r["accept"])
    acc = 1 - sum(misses.values()) / len(rows)
    assert acc >= 0.95, f"intent accuracy {acc:.1%}; misses by (intent, lang): {dict(misses)}"


def test_held_out_phrasings():
    assert len(HELD_OUT) == 30 and len({q for q, _ in HELD_OUT}) == 30
    set_texts = {json.loads(l)["text"] for l in QUESTIONS.read_text(encoding="utf-8").splitlines() if l.strip()}
    assert not set_texts & {q for q, _ in HELD_OUT}  # genuinely held out
    misses = [(q, w, detect_intent(q)) for q, w in HELD_OUT if detect_intent(q) != w]
    assert 1 - len(misses) / len(HELD_OUT) >= 0.90, misses


@pytest.mark.parametrize("text", NOT_QUESTIONS)
def test_no_false_positives(text):
    assert detect_intent(text) is None
