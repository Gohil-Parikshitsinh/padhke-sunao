"""Urgency: levels and boundaries, labels in gu/hi/en, and the urgency sentence that opens the summary."""
import json
from datetime import date, timedelta

import pytest

from padhke_sunao.patram_client import MockBackend, PatramClient
from padhke_sunao.pipeline import run_document
from padhke_sunao.schema import DocResult, ExtractedField, FieldStatus
from padhke_sunao.templates import render_summary
from padhke_sunao.urgency import Urgency, assess_urgency, urgency_label, urgency_sentence

R, U, A = FieldStatus.READ, FieldStatus.UNCLEAR, FieldStatus.ABSENT
TODAY = date(2026, 12, 26)


def doc(doc_type="electricity_bill", due=None, due_status=R, action="Pay the bill", issuer="DGVCL"):
    fields = {
        "doc_type": ExtractedField("doc_type", doc_type, R),
        "issuer": ExtractedField("issuer", issuer, R),
        "amount": ExtractedField("amount", "1240.00", R),
        "due_date": ExtractedField("due_date", due, due_status if due is not None or due_status is not R else A),
        "action": ExtractedField("action", action, R),
        "penalty": ExtractedField("penalty", None, A),
    }
    return DocResult("u", fields)


def in_days(n):
    return (TODAY + timedelta(days=n)).isoformat()


@pytest.mark.parametrize("days,level", [(0, "urgent"), (3, "urgent"), (7, "urgent"), (8, "soon"), (30, "soon"),
                                        (31, "normal"), (400, "normal")])
def test_boundaries(days, level):
    u = assess_urgency(doc(due=in_days(days)), TODAY)
    assert u.level == level and u.days_left == days


def test_passed_date_is_urgent_with_negative_days():
    u = assess_urgency(doc(due=in_days(-4)), TODAY)
    assert u.level == "urgent" and u.days_left == -4 and "date has passed" in u.reasons


def test_legal_notice_urgent_even_without_date():
    u = assess_urgency(doc("legal_notice", action="Reply to the notice"), TODAY)
    assert u.level == "urgent" and u.days_left is None and "legal notice" in u.reasons
    u2 = assess_urgency(doc("legal_notice", due=in_days(60), action="Reply"), TODAY)
    assert u2.level == "urgent" and u2.days_left == 60


@pytest.mark.parametrize("action,why", [
    ("Pay to avoid disconnection of supply", "action: disconnection"),
    ("Submit KYC or your account will be frozen", "action: account freeze"),
    ("Appear before the court on the hearing date", "action: court appearance"),
])
def test_urgent_actions(action, why):
    u = assess_urgency(doc("bank_letter", due=in_days(45), action=action), TODAY)
    assert u.level == "urgent" and why in u.reasons


@pytest.mark.parametrize("action", ["Visit the block office with documents", "Do not appear in person"])
def test_non_urgent_actions(action):
    assert assess_urgency(doc("scheme_notice", due=in_days(45), action=action), TODAY).level == "normal"


def test_unclear_due_date_never_used():
    r = doc(due=in_days(2), due_status=U)  # value present but UNCLEAR: must not make it urgent
    u = assess_urgency(r, TODAY)
    assert u.level == "unknown" and u.days_left is None
    assert assess_urgency(doc(), TODAY).level == "unknown"  # absent
    r = doc("legal_notice", due=in_days(2), due_status=U)
    assert assess_urgency(r, TODAY) .days_left is None and assess_urgency(r, TODAY).level == "urgent"


def test_unclear_action_and_doc_type_never_used():
    r = doc("legal_notice", due=in_days(60), action="Appear in court")
    r.fields["doc_type"] = ExtractedField("doc_type", "legal_notice", U)
    r.fields["action"] = ExtractedField("action", "Appear in court", U)
    assert assess_urgency(r, TODAY).level == "normal"


def test_unnormalized_read_date_treated_as_unknown():
    assert assess_urgency(doc(due="05/01/2027"), TODAY).level == "unknown"


@pytest.mark.parametrize("u,gu,hi,en", [
    (Urgency("urgent", 3, []), "તાત્કાલિક · 3 દિવસ બાકી", "तुरंत · 3 दिन बाकी", "Urgent · 3 days left"),
    (Urgency("urgent", 1, []), "તાત્કાલિક · 1 દિવસ બાકી", "तुरंत · 1 दिन बाकी", "Urgent · 1 day left"),
    (Urgency("urgent", 0, []), "તાત્કાલિક · આજે છેલ્લો દિવસ", "तुरंत · आज आखिरी दिन", "Urgent · last day today"),
    (Urgency("urgent", -2, []), "તાત્કાલિક · તારીખ વીતી ગઈ", "तुरंत · तारीख निकल गई", "Urgent · date passed"),
    (Urgency("urgent", None, []), "તાત્કાલિક", "तुरंत", "Urgent"),
    (Urgency("soon", 12, []), "જલદી · 12 દિવસ બાકી", "जल्दी · 12 दिन बाकी", "Soon · 12 days left"),
    (Urgency("normal", 45, []), "સામાન્ય · 45 દિવસ બાકી", "सामान्य · 45 दिन बाकी", "Normal · 45 days left"),
    (Urgency("unknown", None, []), "તારીખ ખબર નથી", "तारीख पता नहीं", "Date unknown"),
])
def test_labels(u, gu, hi, en):
    assert (urgency_label(u, "gu"), urgency_label(u, "hi"), urgency_label(u, "en")) == (gu, hi, en)


@pytest.mark.parametrize("lang", ["gu", "hi", "en"])
def test_summary_starts_with_urgency_sentence_only_when_urgent_and_today_given(lang):
    urgent = doc(due=in_days(3))
    s = render_summary(urgent, lang, today=TODAY)
    opener = urgency_sentence(assess_urgency(urgent, TODAY), lang)
    assert opener and s.startswith(opener) and "3" in opener
    assert s == opener + " " + render_summary(urgent, lang)  # otherwise unchanged
    assert render_summary(urgent, lang) == render_summary(urgent, lang, today=None)
    soon = doc(due=in_days(20))
    assert render_summary(soon, lang, today=TODAY) == render_summary(soon, lang)
    unclear = doc(due=in_days(1), due_status=U)
    assert render_summary(unclear, lang, today=TODAY) == render_summary(unclear, lang)


def test_summary_opener_variants_en():
    assert render_summary(doc(due=in_days(-1)), "en", today=TODAY).startswith(
        "This is urgent: the last date has already passed.")
    assert render_summary(doc(due=in_days(0)), "en", today=TODAY).startswith("This is urgent: today is the last day.")
    assert render_summary(doc(due=in_days(1)), "en", today=TODAY).startswith("This is urgent: only 1 day is left.")
    legal = doc("legal_notice", due=in_days(20), action="Reply to the notice")
    assert render_summary(legal, "en", today=TODAY).startswith("This is urgent, please act soon.")


def test_unidentified_document_gets_no_urgency_sentence():
    r = doc(due=in_days(2))
    r.fields["doc_type"] = ExtractedField("doc_type", None, U)
    assert render_summary(r, "hi", today=TODAY) == render_summary(r, "hi")


def test_pipeline_passes_today_through():
    raw = json.dumps({"doc_type": {"value": "electricity_bill", "status": "read"},
                      "amount": {"value": "Rs 500", "status": "read"},
                      "due_date": {"value": "29/12/2026", "status": "read"}})
    out = run_document("x.png", PatramClient(MockBackend({"x.png": raw})), langs=("gu", "hi", "en"), today=TODAY)
    assert out.summaries["en"].startswith("This is urgent: only 3 days are left.")
    assert out.summaries["gu"].startswith("આ તાત્કાલિક છે: ફક્ત 3 દિવસ બાકી છે.")
    assert out.summaries["hi"].startswith("यह ज़रूरी है: सिर्फ़ 3 दिन बचे हैं।")
