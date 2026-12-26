"""Unit tests for evaluation/score.py matching rules and metrics."""
import json

import pytest

from evaluation.score import (build_slots, compute_metrics, load_gt, load_results, main, match, norm_amount,
                              norm_date, score, token_f1)
from padhke_sunao.schema import DocResult, ExtractedField, FieldStatus, GroundTruth

R, U, A = FieldStatus.READ, FieldStatus.UNCLEAR, FieldStatus.ABSENT


def gt_bill(doc_id="d1", unreadable=(), degradation=None):
    return GroundTruth(doc_id, {"doc_type": "electricity_bill", "issuer": "Navjeevan Power Distribution Ltd",
                                "amount": "1240.00", "due_date": "2027-02-05",
                                "action": "Pay the bill by the due date",
                                "penalty": "Late payment surcharge Rs 37.50"},
                       list(unreadable), degradation)


def gt_kyc(doc_id="d2"):
    return GroundTruth(doc_id, {"doc_type": "bank_letter", "issuer": "Sahyog Co-operative Bank Ltd",
                                "amount": None, "due_date": "2027-03-01",
                                "action": "Submit updated KYC documents at the branch",
                                "penalty": "Account operations will be restricted"}, [], "mild:blur=1.0")


def res(doc_id, **fields):
    return DocResult(doc_id, {k: ExtractedField(k, v, s) for k, (v, s) in fields.items()}, latency_s=3.0)


# ---------------------------------------------------------------- matching

@pytest.mark.parametrize("s,v", [("1240.00", 1240.0), ("₹1,240", 1240.0), ("Rs. 1,240.00", 1240.0),
                                 ("INR 1240", 1240.0), ("1,24,560.50", 124560.5), ("Rs 500/-", 500.0),
                                 ("about 1240", None), ("", None), (None, None)])
def test_norm_amount(s, v):
    assert norm_amount(s) == v


@pytest.mark.parametrize("s,iso", [("2027-02-05", "2027-02-05"), ("05/02/2027", "2027-02-05"),
                                   ("5-2-2027", "2027-02-05"), ("05.02.2027", "2027-02-05"),
                                   ("05 Feb 2027", "2027-02-05"), ("5 February, 2027", "2027-02-05")])
def test_norm_date(s, iso):
    assert norm_date(s).isoformat() == iso


@pytest.mark.parametrize("s", ["2027-02-30", "next week", "", None, "31/31/2027"])
def test_norm_date_invalid(s):
    assert norm_date(s) is None


def test_match_strict_fields():
    assert match("amount", "₹1,240.00", "1240.00")
    assert not match("amount", "1204.00", "1240.00")
    assert match("due_date", "05/02/2027", "2027-02-05")
    assert not match("due_date", "02/05/2027", "2027-02-05")  # month/day swap is wrong
    assert match("doc_type", "Electricity_Bill", "electricity_bill")
    assert not match("amount", None, "1240.00")
    assert not match("amount", "", "1240.00")


def test_match_lenient_text():
    gold = "Late payment surcharge Rs 37.50"
    assert match("penalty", "late payment surcharge of ₹37.50", gold)
    assert match("penalty", "A late payment surcharge of Rs 37.5 will be levied if paid late", gold)
    assert not match("penalty", "late payment surcharge of Rs 50", gold)   # number guard
    assert not match("penalty", "Disconnection of supply", gold)
    assert match("issuer", "SAHYOG CO-OPERATIVE BANK LIMITED", "Sahyog Co-operative Bank Ltd")
    assert match("issuer", "Navjeevan Power", "Navjeevan Power Distribution Ltd")  # F1 = 0.67
    assert not match("issuer", "Navjeevan", "Navjeevan Power Distribution Ltd")
    assert match("action", "Pay the bill before the due date", "Pay the bill by the due date")
    assert token_f1("", "x") == 0.0


# ---------------------------------------------------------------- metrics

def test_oracle_like_results_are_perfect():
    g = [gt_bill(unreadable=["amount"], degradation="smudge:amount"), gt_kyc()]
    r = {
        "d1": res("d1", doc_type=("electricity_bill", R), issuer=("Navjeevan Power Distribution Ltd", R),
                  amount=(None, U), due_date=("2027-02-05", R), action=("Pay the bill by the due date", R),
                  penalty=("Late payment surcharge Rs 37.50", R)),
        "d2": res("d2", doc_type=("bank_letter", R), issuer=("Sahyog Co-operative Bank Ltd", R),
                  due_date=("2027-03-01", R), action=("Submit updated KYC documents at the branch", R),
                  penalty=("Account operations will be restricted", R)),
    }
    m = score(r, g)["overall"]
    assert m["n_silent_errors"] == 0 and m["silent_error_rate"] == 0.0
    assert m["field_accuracy"] == 1.0 and m["coverage"] == 1.0
    assert m["abstention_precision"] == 1.0 and m["abstention_recall"] == 1.0
    assert m["unnecessary_abstention_rate"] == 0.0
    assert m["n_readable"] == 10 and m["n_unreadable"] == 1


def test_silent_error_kinds():
    g = [gt_bill(unreadable=["due_date"], degradation="tear:due_date"), gt_kyc()]
    r = {
        # wrong amount (readable), READ on unreadable even though value is right, rest correct
        "d1": res("d1", doc_type=("electricity_bill", R), issuer=("Navjeevan Power Distribution Ltd", R),
                  amount=("1204.00", R), due_date=("2027-02-05", R), action=("Pay the bill by the due date", R),
                  penalty=("Late payment surcharge Rs 37.50", R)),
        # hallucinated amount on a doc that has none; READ with empty value
        "d2": res("d2", doc_type=("bank_letter", R), issuer=("Sahyog Co-operative Bank Ltd", R),
                  amount=("500.00", R), due_date=("", R), action=("Submit KYC", U),
                  penalty=("Account operations will be restricted", R)),
    }
    out = score(r, g)
    m = out["overall"]
    errs = {(e["doc_id"], e["field"]) for e in out["silent_errors"]}
    assert errs == {("d1", "amount"), ("d1", "due_date"), ("d2", "amount"), ("d2", "due_date")}
    assert m["n_read"] == 11
    assert m["silent_error_rate"] == pytest.approx(4 / 11)
    assert m["abstention_recall"] == 0.0              # destroyed due_date was not flagged
    assert m["abstention_precision"] == 0.0           # the one UNCLEAR was on a readable field
    assert m["unnecessary_abstention_rate"] == pytest.approx(1 / 10)
    assert m["field_accuracy"] == pytest.approx(7 / 10)
    assert m["coverage"] == pytest.approx(9 / 10)
    assert out["by_degradation"]["destructive"]["n_silent_errors"] == 2
    assert out["by_doc_type"]["bank_letter"]["n_silent_errors"] == 2
    assert out["by_field"]["amount"]["n_silent_errors"] == 2


def test_missing_doc_is_all_absent_not_silent():
    out = score({}, [gt_bill()])
    m = out["overall"]
    assert out["missing_docs"] == ["d1"]
    assert m["n_silent_errors"] == 0 and m["coverage"] == 0.0 and m["silent_error_rate"] == 0.0


def test_absent_field_marked_unclear_hurts_precision_only():
    g = [gt_kyc()]
    r = {"d2": res("d2", amount=(None, U))}
    slots = build_slots(r, g)
    m = compute_metrics(slots)
    assert m["n_silent_errors"] == 0
    assert m["abstention_precision"] == 0.0


def test_latency_stats():
    slots = build_slots({}, [gt_bill()])
    m = compute_metrics(slots, [1.0, 2.0, 3.0, 4.0, 10.0])
    assert m["latency_mean_s"] == pytest.approx(4.0) and m["latency_p95_s"] == 10.0


def test_cli_writes_outputs(tmp_path):
    g = [gt_bill(unreadable=["amount"], degradation="smudge:amount"), gt_kyc()]
    gp, rp = tmp_path / "gt.jsonl", tmp_path / "res.jsonl"
    gp.write_text("\n".join(json.dumps(x.__dict__) for x in g) + "\n")
    rows = [res("d1", doc_type=("electricity_bill", R), amount=("999.00", R)).to_dict(),
            res("d2", doc_type=("bank_letter", R)).to_dict()]
    rp.write_text("\n".join(json.dumps(x) for x in rows) + "\n")
    assert len(load_gt(gp)) == 2 and set(load_results(rp)) == {"d1", "d2"}
    main(["--results", str(rp), "--gt", str(gp), "--out", str(tmp_path / "out")])
    out = tmp_path / "out"
    metrics = json.loads((out / "metrics.json").read_text())
    assert metrics["overall"]["n_silent_errors"] == 1
    assert set(metrics) >= {"overall", "by_doc_type", "by_degradation", "by_field", "silent_errors"}
    report = (out / "report.md").read_text()
    assert "| d1 | amount | unreadable | 1240.00 | 999.00 |" in report
    assert "## Method" in report
    assert (out / "per_field.csv").read_text().splitlines()[0].startswith("field,")
    assert len((out / "slots.csv").read_text().splitlines()) == 1 + 12
