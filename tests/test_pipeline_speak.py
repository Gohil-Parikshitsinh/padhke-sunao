"""Tests for templates.py and pipeline.py (MockBackend only, no network)."""
import json
import re
from datetime import date

import pytest

from padhke_sunao.parser import unpack_raw
from padhke_sunao.patram_client import MockBackend, PatramClient
from padhke_sunao.pipeline import PipelineOutput, run_document
from padhke_sunao.schema import FIELD_NAMES, DocResult, DocType, ExtractedField, FieldStatus
from padhke_sunao.templates import MONTHS, T, render_summary, speak_amount, speak_date

R, U, A = FieldStatus.READ, FieldStatus.UNCLEAR, FieldStatus.ABSENT
TODAY = date(2026, 12, 26)
GUJARATI = re.compile(r"[\u0A80-\u0AFF]")
DEVANAGARI = re.compile(r"[\u0900-\u097F]")
KNOWN_TYPES = [d.value for d in DocType if d is not DocType.UNKNOWN]


def res(**fields):
    out = {}
    for k, v in fields.items():
        out[k] = ExtractedField(k, *v) if isinstance(v, tuple) else ExtractedField(k, v, R)
    return DocResult("t", out)


def full(doc_type):
    return res(doc_type=doc_type, issuer="Test Office", amount="1240.00", due_date="2027-01-05",
               action="Pay the amount", penalty="Late fee Rs. 50")


def sentences(text):
    return [s for s in re.split(r"[.।]\s*", text) if s.strip()]


# ------------------------------------------------------------------ helpers

def test_speak_amount_indian_grouping_and_paise():
    assert speak_amount("1240.00", "gu") == "1,240 રૂપિયા"
    assert speak_amount("124000.50", "hi") == "1,24,000 रुपये 50 पैसे"
    assert speak_amount("12345678.00", "en") == "1,23,45,678 rupees"


@pytest.mark.parametrize("lang", ["gu", "hi", "en"])
def test_speak_date_native_month(lang):
    assert speak_date("2027-01-05", lang) == f"5 {MONTHS[lang][0]} 2027"
    assert speak_date("2027-12-31", lang).startswith("31 " + MONTHS[lang][11])


# ------------------------------------------------------------------ every doc type x language

@pytest.mark.parametrize("lang", ["gu", "hi", "en"])
@pytest.mark.parametrize("doc_type", KNOWN_TYPES)
def test_full_summary_every_type_and_language(doc_type, lang):
    s = render_summary(full(doc_type), lang)
    assert "1,240" in s and "2027" in s and MONTHS[lang][0] in s
    assert "Test Office" in s
    assert 2 <= len(sentences(s)) <= 4 + 1  # short (late-fee phrase may add a clause, not a sentence)
    if lang == "gu":
        assert GUJARATI.search(s) and not DEVANAGARI.search(s)
    elif lang == "hi":
        assert DEVANAGARI.search(s) and not GUJARATI.search(s)
    else:
        assert not GUJARATI.search(s) and not DEVANAGARI.search(s)


def test_gujarati_bill_exact():
    s = render_summary(full("electricity_bill"), "gu")
    assert s == ("આ Test Office તરફથી આવેલ વીજળીનું બિલ છે. રકમ 1,240 રૂપિયા છે અને છેલ્લી તારીખ 5 જાન્યુઆરી 2027 છે. "
                 "તમારે બિલ ભરવાનું છે. સમયસર ન કરો તો 50 રૂપિયા વધારાનો દંડ લાગી શકે છે.")


def test_hindi_legal_exact():
    r = res(doc_type="legal_notice", issuer="Civil Court", due_date="2027-02-10", action="Appear for hearing",
            penalty="Ex-parte proceedings will follow")
    assert render_summary(r, "hi") == ("यह Civil Court की ओर से कानूनी नोटिस है। आखिरी तारीख 10 फ़रवरी 2027 है। "
                                       "आपको अदालत में हाज़िर होना है। समय पर न करने पर आपके खिलाफ़ कानूनी कार्रवाई हो सकती है।")


# ------------------------------------------------------------------ unclear handling

@pytest.mark.parametrize("lang", ["gu", "hi", "en"])
@pytest.mark.parametrize("name", ["issuer", "amount", "due_date", "action", "penalty"])
def test_each_unclear_field_gets_check_sentence(name, lang):
    r = full("electricity_bill")
    r.fields[name] = ExtractedField(name, "1,2?0", U, "blurred")
    s = render_summary(r, lang)
    assert T[lang]["unclear"][name] in s
    if name == "amount":
        assert "1,240" not in s and "1,2?0" not in s  # never speak the doubtful value


@pytest.mark.parametrize("lang", ["gu", "hi", "en"])
def test_unidentified_doc_type(lang):
    for dt in [("x", U, "blurred"), "unknown", (None, A)]:
        r = full("electricity_bill")
        r.fields["doc_type"] = ExtractedField("doc_type", *dt) if isinstance(dt, tuple) else ExtractedField("doc_type", dt, R)
        s = render_summary(r, lang)
        assert s == T[lang]["unidentified"] and "1,240" not in s


@pytest.mark.parametrize("lang", ["gu", "hi", "en"])
def test_all_unclear_case(lang):
    r = DocResult("u", {n: ExtractedField(n, None, U, "unparseable model output") for n in FIELD_NAMES})
    assert render_summary(r, lang) == T[lang]["unidentified"]


def test_absent_fields_are_skipped_silently():
    r = res(doc_type="bank_letter", issuer="SBI", amount=(None, A), due_date=(None, A), action="Update KYC",
            penalty=(None, A))
    s = render_summary(r, "en")
    assert s == "This is a bank letter from SBI. You need to submit your KYC documents to the bank."


def test_past_due_date_spoken_as_passed():
    r = full("electricity_bill")
    r.fields["due_date"] = ExtractedField("due_date", "2026-12-01", R, "date has passed")
    assert "વીતી ગઈ" in render_summary(r, "gu")
    assert "निकल चुकी" in render_summary(r, "hi")


def test_unnormalized_read_value_never_spoken():
    r = full("electricity_bill")
    r.fields["amount"] = ExtractedField("amount", "Rs 1,2,40", R)
    s = render_summary(r, "en")
    assert "1,2,40" not in s and T["en"]["unclear"]["amount"] in s


def test_negated_action_not_paraphrased():
    r = full("bank_letter")
    r.fields["action"] = ExtractedField("action", "Do not pay anyone claiming to be from the bank", R)
    s = render_summary(r, "gu")
    assert "Do not pay anyone" in s and "પૈસા ભરવાના" not in s


def test_unsupported_language():
    with pytest.raises(ValueError):
        render_summary(full("bank_letter"), "ta")


# ------------------------------------------------------------------ pipeline

def _f(v, s="read", r=None):
    return {"value": v, "status": s, "reason": r}


def test_pipeline_end_to_end_messy_output():
    raw = "Here you go:\n```json\n" + json.dumps({
        "doc_type": _f("electricity_bill"), "issuer": _f("DGVCL"), "amount": _f("₹ 1,240/-"),
        "due_date": _f("05-01-2027"), "action": _f("Pay the bill"), "penalty": _f(None, "absent")}) + "\n```"
    backend = MockBackend({"bill.png": raw})
    out = run_document("bill.png", PatramClient(backend), today=TODAY)
    assert isinstance(out, PipelineOutput)
    assert out.result.doc_id == "bill"
    assert out.result.get("amount").value == "1240.00"
    assert unpack_raw(out.result.raw_model_output)[0] == raw  # verification envelope keeps the extraction text
    assert out.result.latency_s is not None and out.result.latency_s >= 0
    assert set(out.summaries) == {"gu", "hi"}
    assert "1,240" in out.summaries["gu"] and "5 જાન્યુઆરી 2027" in out.summaries["gu"]
    assert "Pay the bill" not in out.summaries["hi"]
    assert len(backend.calls) == 3 and "JSON" in backend.calls[0][1]  # extract + verify amount + verify due date


def test_pipeline_applies_rules_and_doc_id_override():
    raw = json.dumps({"doc_type": _f("electricity_bill"), "amount": _f("0"), "due_date": _f("05/01/2031")})
    out = run_document("x.png", PatramClient(MockBackend({"x.png": raw})), langs=("en",), today=TODAY, doc_id="D42")
    assert out.result.doc_id == "D42"
    assert out.result.get("amount").status is U and out.result.get("due_date").status is U
    assert "amount is not clear" in out.summaries["en"] and "last date is not clear" in out.summaries["en"]


def test_pipeline_garbage_output():
    out = run_document("g.png", PatramClient(MockBackend(default="I'm sorry, the image is too blurry.")), today=TODAY)
    assert all(f.status is U for f in out.result.fields.values())
    assert out.summaries["gu"] == T["gu"]["unidentified"]


def test_pipeline_backend_exception_becomes_unclear():
    class Boom:
        def generate(self, image_path, prompt):
            raise RuntimeError("CUDA out of memory")

    out = run_document("b.png", PatramClient(Boom()), langs=("gu", "hi", "en"), today=TODAY)
    assert all(f.status is U and "model call failed" in f.reason for f in out.result.fields.values())
    assert out.result.raw_model_output is None
    assert out.summaries["hi"] == T["hi"]["unidentified"]
