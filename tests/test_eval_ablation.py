"""Ablations rebuilt from raw model output: baseline (speak everything) vs no_rules vs full pipeline."""
import json
from datetime import date

from evaluation.ablation import ablate
from evaluation.score import main, score
from padhke_sunao.patram_client import MockBackend, PatramClient
from padhke_sunao.pipeline import run_document
from padhke_sunao.schema import DocResult, FieldStatus, GroundTruth

GT = GroundTruth("d1", {"doc_type": "electricity_bill", "issuer": "Navjeevan Power Distribution Ltd",
                        "amount": "1240.00", "due_date": "2027-02-05", "action": "Pay the bill by the due date",
                        "penalty": "Late payment surcharge Rs 37.50"}, ["amount"], "smudge:amount",
                 "data/testset/images/x.jpg")

RAW = json.dumps({
    "doc_type": {"value": "electricity_bill", "status": "read"},
    "issuer": {"value": "Navjeevan Power Distribution Ltd", "status": "read"},
    "amount": {"value": "Rs 1,840", "status": "unclear", "reason": "smudged"},   # model guessed but hedged
    "due_date": {"value": "05/02/2027", "status": "read"},
    "action": {"value": "Pay the bill by the due date", "status": "read"},
    "penalty": {"value": "Late payment surcharge of Rs 37.50", "status": "read"},
})


def test_baseline_speaks_hedged_values():
    r = DocResult("d1", raw_model_output=RAW)
    base, ok = ablate(r, "baseline")
    assert ok and base.get("amount").status is FieldStatus.READ and base.get("amount").value == "1840.00"
    nr, _ = ablate(r, "no_rules")
    assert nr.get("amount").status is FieldStatus.UNCLEAR


def test_unparseable_raw_is_skipped():
    out = score({"d1": DocResult("d1", raw_model_output="<simulated:oracle>")}, [GT])
    assert "baseline" not in out and "no_rules" not in out


def test_end_to_end_through_real_pipeline(tmp_path):
    client = PatramClient(MockBackend({GT.image_path: RAW}))
    res = run_document(GT.image_path, client, langs=("hi",), today=date(2027, 1, 10), doc_id="d1").result
    out = score({"d1": res}, [GT])
    assert out["overall"]["n_silent_errors"] == 0                      # full pipeline: amount stays unclear
    assert out["no_rules"]["overall"]["n_silent_errors"] == 0
    assert out["baseline"]["overall"]["n_silent_errors"] == 1          # naive pipeline speaks the guess
    assert out["baseline"]["silent_error_rate"] > out["overall"]["silent_error_rate"]
    assert out["baseline"]["silent_errors"][0]["field"] == "amount"
    # CLI path writes the ablation table
    rp, gp = tmp_path / "r.jsonl", tmp_path / "g.jsonl"
    rp.write_text(json.dumps(res.to_dict()) + "\n")
    gp.write_text(json.dumps(GT.__dict__) + "\n")
    main(["--results", str(rp), "--gt", str(gp), "--out", str(tmp_path / "o")])
    rep = (tmp_path / "o" / "report.md").read_text()
    assert "## Ablation" in rep and "| baseline |" in rep
    m = json.loads((tmp_path / "o" / "metrics.json").read_text())
    assert m["baseline"]["silent_error_rate"] == 1 / 6
