"""Tests for prompt.py, parser.py and rules.py. Realistic messy model outputs, no network, no GPU."""
import json
from datetime import date

import pytest

from padhke_sunao.parser import UNPARSEABLE_REASON, normalize_amount, normalize_date, parse_model_output
from padhke_sunao.prompt import build_extraction_prompt
from padhke_sunao.rules import DATE_PASSED_REASON, REQUIRED_MISSING_REASON, apply_safety_rules
from padhke_sunao.schema import FIELD_NAMES, DocResult, DocType, ExtractedField, FieldStatus

R, U, A = FieldStatus.READ, FieldStatus.UNCLEAR, FieldStatus.ABSENT
TODAY = date(2026, 12, 26)


def f(value, status="read", reason=None):
    return {"value": value, "status": status, "reason": reason}


def bill(**over):
    d = {
        "doc_type": f("electricity_bill"),
        "issuer": f("Uttar Gujarat Vij Company Ltd"),
        "amount": f("Rs. 1,240.00"),
        "due_date": f("05/01/2027"),
        "action": f("Pay the bill"),
        "penalty": f("Late payment surcharge Rs. 25"),
    }
    d.update(over)
    return json.dumps(d, ensure_ascii=False)


# ------------------------------------------------------------------ prompt

def test_prompt_mentions_every_field_doctype_and_unclear_rule():
    p = build_extraction_prompt()
    for name in FIELD_NAMES:
        assert f'"{name}"' in p
    for dt in DocType:
        assert f'"{dt.value}"' in p
    assert "unclear" in p and "Never guess" in p and "ONLY one JSON object" in p


# ------------------------------------------------------------------ amount / date normalizers

@pytest.mark.parametrize("raw,want", [
    ("Rs. 1,240.00", "1240.00"), ("₹1240", "1240.00"), ("1,24,000/-", "124000.00"),
    ("Rs 1,24,000 only", "124000.00"), ("INR 124,000.50", "124000.50"), ("1240.5", "1240.50"),
    ("₹ 12,34,567.89", "1234567.89"), (850, "850.00"), ("Rs.500/-", "500.00"),
])
def test_normalize_amount_ok(raw, want):
    assert normalize_amount(raw) == want


@pytest.mark.parametrize("raw", ["1,2,40", "1.240,00", "one thousand", "12?0", "Rs 500 or 600", "", None, "1.240"])
def test_normalize_amount_rejects_doubtful(raw):
    assert normalize_amount(raw) is None


@pytest.mark.parametrize("raw,want", [
    ("05/01/2027", "2027-01-05"), ("05-01-2027", "2027-01-05"), ("5.1.2027", "2027-01-05"),
    ("5 Jan 2027", "2027-01-05"), ("05-Jan-2027", "2027-01-05"), ("5th January, 2027", "2027-01-05"),
    ("Jan 5, 2027", "2027-01-05"), ("2027-01-05", "2027-01-05"), ("05/01/27", "2027-01-05"),
    ("on or before 15 Sept 2027", "2027-09-15"),
])
def test_normalize_date_ok(raw, want):
    assert normalize_date(raw) == want


@pytest.mark.parametrize("raw", ["31/02/2027", "5 Jxn 2027", "next Monday", "05/01/2027 or 10/01/2027", "13/13/2027", ""])
def test_normalize_date_rejects(raw):
    assert normalize_date(raw) is None


# ------------------------------------------------------------------ parser: messy outputs

def test_parse_clean_bill():
    r = parse_model_output("d1", bill())
    assert r.get("doc_type").value == "electricity_bill" and r.get("doc_type").status is R
    assert r.get("amount").value == "1240.00" and r.get("amount").status is R
    assert r.get("due_date").value == "2027-01-05"
    assert r.get("issuer").value == "Uttar Gujarat Vij Company Ltd"
    assert r.raw_model_output == bill()


def test_parse_code_fence_with_prose():
    raw = "Sure! Here is the extracted information:\n```json\n" + bill() + "\n```\nLet me know if you need more."
    r = parse_model_output("d2", raw)
    assert r.get("amount").value == "1240.00" and r.get("amount").status is R


def test_parse_single_quotes_and_trailing_comma():
    raw = ("{'doc_type': {'value': 'bank_letter', 'status': 'read', 'reason': None}, "
           "'issuer': {'value': 'State Bank of India', 'status': 'read'}, "
           "'action': {'value': 'Update KYC at branch', 'status': 'read'},}")
    r = parse_model_output("d3", raw)
    assert r.get("doc_type").value == "bank_letter"
    assert r.get("action").value == "Update KYC at branch" and r.get("action").status is R
    assert r.get("amount").status is A  # not required for bank letters


def test_parse_braces_inside_strings_and_null_literals():
    raw = '{"doc_type": {"value": "scheme_notice", "status": "read", "reason": null}, ' \
          '"action": {"value": "Submit form {A} at taluka office", "status": "read", "reason": null}}'
    r = parse_model_output("d4", raw)
    assert r.get("action").value == "Submit form {A} at taluka office"


def test_parse_blurred_amount_unclear_kept():
    r = parse_model_output("d5", bill(amount=f("Rs. 1,2?0", "unclear", "digits blurred")))
    a = r.get("amount")
    assert a.status is U and a.reason == "digits blurred"


def test_parse_read_but_unnormalizable_amount_becomes_unclear():
    r = parse_model_output("d6", bill(amount=f("Rs. 1,2,40")))
    assert r.get("amount").status is U and "could not normalize amount" in r.get("amount").reason


def test_parse_read_but_invalid_date_becomes_unclear():
    r = parse_model_output("d7", bill(due_date=f("31/02/2027")))
    assert r.get("due_date").status is U and "could not normalize date" in r.get("due_date").reason


@pytest.mark.parametrize("raw", ["", "I cannot read this image.", "{not json at all", '["a", "b"]', '{"foo": 1}'])
def test_unparseable_output_all_unclear(raw):
    r = parse_model_output("d8", raw)
    assert set(r.fields) == set(FIELD_NAMES)
    assert all(x.status is U and x.reason == UNPARSEABLE_REASON for x in r.fields.values())
    assert r.raw_model_output == raw


def test_missing_required_field_unclear_other_absent():
    raw = json.dumps({"doc_type": f("electricity_bill"), "issuer": f("DGVCL"), "amount": f("₹980")})
    r = parse_model_output("d9", raw)
    assert r.get("due_date").status is U and r.get("due_date").reason == REQUIRED_MISSING_REASON
    assert r.get("penalty").status is A and r.get("action").status is A


def test_doc_type_aliases_and_bad_doc_type():
    assert parse_model_output("a", json.dumps({"doc_type": f("Electricity Bill")})).get("doc_type").value == "electricity_bill"
    assert parse_model_output("b", json.dumps({"doc_type": f("court-notice")})).get("doc_type").value == "legal_notice"
    bad = parse_model_output("c", json.dumps({"doc_type": f("ration card")})).get("doc_type")
    assert bad.status is U and "document type" in bad.reason


def test_bare_values_status_synonyms_and_unknown_status():
    raw = json.dumps({"doc_type": "legal_notice", "issuer": {"value": "Adv. R. Patel", "status": "Illegible"},
                      "action": {"value": "Appear in court", "status": "maybe"}, "due_date": "10 Feb 2027",
                      "penalty": {"value": None, "status": "not found"}})
    r = parse_model_output("d10", raw)
    assert r.get("doc_type").status is R and r.get("due_date").value == "2027-02-10"
    assert r.get("issuer").status is U
    assert r.get("action").status is U and "unknown status" in r.get("action").reason
    assert r.get("penalty").status is A


def test_read_with_empty_value_never_trusted():
    r = parse_model_output("d11", bill(issuer=f("", "read")))
    assert r.get("issuer").status is U


def test_nested_fields_key_and_numeric_amount():
    raw = json.dumps({"fields": {"doc_type": f("electricity_bill"), "amount": f(1240), "due_date": f("2027-01-05")}})
    r = parse_model_output("d12", raw)
    assert r.get("amount").value == "1240.00" and r.get("amount").status is R


# ------------------------------------------------------------------ rules

def doc(**fields):
    return DocResult("r", {k: ExtractedField(k, *v) if isinstance(v, tuple) else ExtractedField(k, v, R)
                           for k, v in fields.items()})


def test_rules_keep_good_bill_and_do_not_mutate_input():
    r = parse_model_output("ok", bill())
    out = apply_safety_rules(r, TODAY)
    assert all(x.status in (R, A) for x in out.fields.values())
    assert out.get("due_date").reason is None
    assert out is not r


@pytest.mark.parametrize("amount", ["0.00", "-50.00", "200000000.00", "12,40"])
def test_rules_demote_bad_amounts(amount):
    out = apply_safety_rules(doc(doc_type="electricity_bill", amount=amount, due_date="2027-01-05"), TODAY)
    assert out.get("amount").status is U and out.get("amount").reason.startswith("failed rule:")


@pytest.mark.parametrize("d", ["2030-01-05", "2019-06-01", "2027-02-30", "05/01/2027"])
def test_rules_demote_bad_dates(d):
    out = apply_safety_rules(doc(doc_type="legal_notice", action="Appear in court", due_date=d), TODAY)
    assert out.get("due_date").status is U


def test_rules_past_date_noted_but_kept_read():
    out = apply_safety_rules(doc(doc_type="electricity_bill", amount="500.00", due_date="2026-12-01"), TODAY)
    assert out.get("due_date").status is R and out.get("due_date").reason == DATE_PASSED_REASON


def test_rules_unknown_doc_type_and_empty_read():
    out = apply_safety_rules(doc(doc_type="unknown", issuer=("", R)), TODAY)
    assert out.get("doc_type").status is U and out.get("issuer").status is U


@pytest.mark.parametrize("dtype,needed", [
    ("electricity_bill", ["amount", "due_date"]), ("bank_letter", ["action"]),
    ("scheme_notice", ["action"]), ("legal_notice", ["action", "due_date"]),
])
def test_rules_required_fields(dtype, needed):
    out = apply_safety_rules(doc(doc_type=dtype, issuer="X", penalty=(None, A)), TODAY)
    for n in needed:
        assert out.get(n).status is U and out.get(n).reason == REQUIRED_MISSING_REASON
    assert out.get("penalty").status is A


def test_rules_never_promote_unclear():
    r = doc(doc_type="electricity_bill", amount=("1240.00", U, "blurred"), due_date=("2027-01-05", U, "cut off"))
    out = apply_safety_rules(r, TODAY)
    assert out.get("amount").status is U and out.get("amount").reason == "blurred"
    assert out.get("due_date").status is U


def test_end_to_end_parse_then_rules_unparseable_stays_unclear():
    out = apply_safety_rules(parse_model_output("x", "garbage"), TODAY)
    assert all(x.status is U for x in out.fields.values())
