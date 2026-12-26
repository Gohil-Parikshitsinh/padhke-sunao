"""Verify-before-speaking: second reading of amount / due_date, and the offline no_verify ablation."""
import json
from datetime import date

import pytest

from evaluation.ablation import ablate
from evaluation.score import score
from padhke_sunao.parser import pack_raw, parse_model_output, unpack_raw
from padhke_sunao.patram_client import PatramClient
from padhke_sunao.pipeline import run_document
from padhke_sunao.schema import FieldStatus, GroundTruth
from padhke_sunao.templates import T
from padhke_sunao.verify import (
    VERIFY_FAILED_REASON,
    VERIFY_PROMPTS,
    answer_value,
    extract_amount,
    undo_verification,
)

R, U = FieldStatus.READ, FieldStatus.UNCLEAR
TODAY = date(2026, 12, 26)


def _f(v, s="read", r=None):
    return {"value": v, "status": s, "reason": r}


EXTRACT = json.dumps({
    "doc_type": _f("electricity_bill"), "issuer": _f("Navjeevan Power Distribution Ltd"),
    "amount": _f("Rs. 1,240.00"), "due_date": _f("05/02/2027"), "action": _f("Pay the bill"),
    "penalty": _f("Late payment surcharge Rs 37.50"),
})


class PromptBackend:
    """Answers by prompt: the extraction prompt gets EXTRACT, verification prompts get the given answers."""

    def __init__(self, amount="Rs. 1,240.00", due_date="05/02/2027", extract=EXTRACT, fail=()):
        self.answers = {VERIFY_PROMPTS["amount"]: amount, VERIFY_PROMPTS["due_date"]: due_date}
        self.extract, self.fail, self.calls = extract, set(fail), []

    def generate(self, image_path, prompt):
        which = next((k for k, p in VERIFY_PROMPTS.items() if p == prompt), "extract")
        self.calls.append(which)
        if which in self.fail:
            raise RuntimeError("CUDA out of memory")
        return self.answers[prompt] if which != "extract" else self.extract


def run(backend, **kw):
    return run_document("bill.png", PatramClient(backend), langs=("gu", "en"), today=TODAY, doc_id="d1", **kw)


# ------------------------------------------------------------------ answer normalization

@pytest.mark.parametrize("ans,want", [
    ("Rs. 1,240.00", "1240.00"), ("₹1240/-", "1240.00"), ("The total amount payable is Rs 1,240.", "1240.00"),
    ("Total: 1,24,000.50 (due 05/02/2027)", "124000.50"), ("Rs 1,240 or Rs 1,840", None), ("1,2,40", None),
    ("no amount", None),
])
def test_extract_amount(ans, want):
    assert extract_amount(ans) == want


@pytest.mark.parametrize("field,ans,want", [
    ("amount", "UNCLEAR", (None, "unclear")),
    ("amount", "The amount is not clearly legible.", (None, "unclear")),
    ("due_date", "5th February 2027", ("2027-02-05", "value")),
    ("due_date", "Last date: 05-02-2027", ("2027-02-05", "value")),
    ("due_date", "31/02/2027", (None, "unclear")),
    ("amount", "", (None, "unclear")),
    ("amount", '{"value": "Rs 1,240", "status": "read"}', ("1240.00", "value")),
    ("amount", json.dumps({"amount": _f("Rs 99", "unclear")}), (None, "unclear")),
    ("due_date", EXTRACT, ("2027-02-05", "value")),  # model repeated the whole extraction JSON
])
def test_answer_value(field, ans, want):
    assert answer_value(field, ans) == want


# ------------------------------------------------------------------ pipeline behaviour

def test_agreement_keeps_read_and_reason():
    b = PromptBackend(amount="₹ 1,240/-", due_date="5 Feb 2027")
    out = run(b)
    assert b.calls == ["extract", "amount", "due_date"]
    for name, val in (("amount", "1240.00"), ("due_date", "2027-02-05")):
        f = out.result.get(name)
        assert f.status is R and f.value == val and f.reason is None
    assert "1,240" in out.summaries["en"]
    extract_raw, info = unpack_raw(out.result.raw_model_output)
    assert extract_raw == EXTRACT
    assert info["amount"] == {"first_value": "1240.00", "first_reason": None, "answer": "₹ 1,240/-",
                              "second_value": "1240.00", "outcome": "agree"}


def test_disagreement_demotes_and_is_not_spoken():
    out = run(PromptBackend(amount="Rs. 1,840.00"))
    a = out.result.get("amount")
    assert a.status is U and a.reason.startswith(VERIFY_FAILED_REASON) and "1840.00" in a.reason
    assert out.result.get("due_date").status is R
    assert "1,240" not in out.summaries["en"] and "1,840" not in out.summaries["en"]
    assert T["en"]["unclear"]["amount"] in out.summaries["en"] and T["gu"]["unclear"]["amount"] in out.summaries["gu"]


def test_unclear_answer_demotes():
    out = run(PromptBackend(due_date="UNCLEAR"))
    d = out.result.get("due_date")
    assert d.status is U and d.reason == f"{VERIFY_FAILED_REASON}: second reading unclear"
    assert unpack_raw(out.result.raw_model_output)[1]["due_date"]["outcome"] == "unclear"


def test_backend_failure_in_verify_demotes_never_promotes():
    out = run(PromptBackend(fail={"amount"}))
    a = out.result.get("amount")
    assert a.status is U and "verification call failed" in a.reason
    info = unpack_raw(out.result.raw_model_output)[1]
    assert info["amount"]["outcome"] == "error" and "CUDA out of memory" in info["amount"]["error"]
    # an UNCLEAR field from extraction is never asked about, so it can never be promoted
    hedged = json.dumps({**json.loads(EXTRACT), "amount": _f("Rs. 1,2?0", "unclear", "blurred")})
    b = PromptBackend(extract=hedged)
    out = run(b)
    assert "amount" not in b.calls and out.result.get("amount").status is U
    assert out.result.get("amount").reason == "blurred"


def test_verify_false_path_unchanged():
    b = PromptBackend(amount="Rs. 1,840.00", due_date="UNCLEAR")  # would demote both if asked
    out = run(b, verify=False)
    assert b.calls == ["extract"]
    assert out.result.raw_model_output == EXTRACT
    assert out.result.get("amount").status is R and out.result.get("due_date").status is R
    # identical to the verify=True result when both readings agree, apart from the stored raw
    on = run(PromptBackend())
    assert {k: (f.value, f.status, f.reason) for k, f in on.result.fields.items()} == \
           {k: (f.value, f.status, f.reason) for k, f in out.result.fields.items()}
    assert on.summaries == out.summaries


def test_rule_demoted_and_past_date_fields():
    past = json.dumps({**json.loads(EXTRACT), "due_date": _f("01/12/2026"), "amount": _f("Rs. 0")})
    b = PromptBackend(extract=past, due_date="01/12/2026")
    out = run(b)
    assert "amount" not in b.calls  # already UNCLEAR by the rules
    d = out.result.get("due_date")
    assert d.status is R and d.reason == "date has passed"  # agreement keeps the rule note


def test_nothing_to_verify_keeps_plain_raw():
    b = PromptBackend(extract="garbage")
    out = run(b)
    assert b.calls == ["extract"] and out.result.raw_model_output == "garbage"


def test_envelope_is_transparent_to_parser_and_other_ablations():
    env = pack_raw(EXTRACT, {"amount": {"outcome": "agree"}})
    assert parse_model_output("x", env).get("amount").value == "1240.00"
    assert unpack_raw("plain text") == ("plain text", None)
    assert unpack_raw('{"padhke_raw": broken') == ('{"padhke_raw": broken', None)


# ------------------------------------------------------------------ ablation reproduces the no-verify numbers

GT = GroundTruth("d1", {"doc_type": "electricity_bill", "issuer": "Navjeevan Power Distribution Ltd",
                        "amount": "1840.00", "due_date": "2027-02-05", "action": "Pay the bill",
                        "penalty": "Late payment surcharge Rs 37.50"}, [], None, "bill.png")


def test_no_verify_ablation_reproduces_verify_off_run():
    # extraction misreads 1840 as 1240; the second reading disagrees -> verification catches a silent error
    on = run(PromptBackend(amount="Rs. 1,840.00")).result
    off = run(PromptBackend(amount="Rs. 1,840.00"), verify=False).result
    rebuilt, had = undo_verification(on)
    assert had
    assert {k: (f.value, f.status, f.reason) for k, f in rebuilt.fields.items()} == \
           {k: (f.value, f.status, f.reason) for k, f in off.fields.items()}

    m_on, m_off = score({"d1": on}, [GT]), score({"d1": off}, [GT], ablations=False)
    assert m_on["overall"]["n_silent_errors"] == 0 and m_off["overall"]["n_silent_errors"] == 1
    def no_lat(d):  # latency legitimately differs (verification makes extra calls); every quality number must match
        return {k: v for k, v in d.items() if not k.startswith("latency")}

    assert no_lat(m_on["no_verify"]["overall"]) == no_lat(m_off["overall"])  # same numbers as a real verify=False run
    assert m_on["no_verify"]["silent_errors"] == m_off["silent_errors"]
    assert m_on["no_rules"]["overall"]["n_silent_errors"] == 1       # other ablations still read the extraction


def test_no_verify_ablation_skipped_without_records():
    off = run(PromptBackend(), verify=False).result
    assert ablate(off, "no_verify")[1] is False
    assert "no_verify" not in score({"d1": off}, [GT])
