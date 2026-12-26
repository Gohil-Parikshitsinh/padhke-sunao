"""Simulated runs must rank as expected under the scorer."""
import json
from pathlib import Path

import pytest

from evaluation.score import load_gt, score
from evaluation.simulate import main as sim_main
from evaluation.simulate import simulate
from padhke_sunao.schema import GroundTruth

ROOT = Path(__file__).resolve().parents[1]
REAL_GT = ROOT / "data/testset/ground_truth.jsonl"


def toy_gt():
    base = {"doc_type": "electricity_bill", "issuer": "Navjeevan Power Distribution Ltd", "amount": "1240.00",
            "due_date": "2027-02-05", "action": "Pay the bill by the due date",
            "penalty": "Late payment surcharge Rs 37.50"}
    kyc = dict(base, doc_type="bank_letter", issuer="Sahyog Co-operative Bank Ltd", amount=None,
               action="Submit updated KYC documents at the branch", penalty="Account operations will be restricted")
    gts = []
    for i in range(12):
        v = base if i % 2 else kyc
        unr = [["amount"], ["due_date"], ["issuer", "due_date"]][i % 3] if i >= 6 and v["amount"] else \
            (["due_date"] if i >= 6 else [])
        gts.append(GroundTruth(f"t{i}", dict(v), unr, ("x:" + "+".join(unr)) if unr else (None if i < 3 else "mild:blur")))
    return gts


@pytest.fixture(params=["toy", "real"])
def gts(request):
    if request.param == "real":
        if not REAL_GT.exists():
            pytest.skip("committed test set not present")
        return load_gt(REAL_GT)
    return toy_gt()


def run(gts, kind):
    return score({r.doc_id: r for r in simulate(gts, kind)}, gts)["overall"]


def test_oracle_perfect(gts):
    m = run(gts, "oracle")
    assert m["n_silent_errors"] == 0 and m["silent_error_rate"] == 0.0
    assert m["field_accuracy"] == 1.0 and m["coverage"] == 1.0
    assert m["abstention_precision"] == 1.0 and m["abstention_recall"] == 1.0
    assert m["unnecessary_abstention_rate"] == 0.0


def test_guesser_has_silent_errors(gts):
    m = run(gts, "guesser")
    assert m["n_silent_errors"] >= m["n_unreadable"] > 0   # every destroyed field was guessed
    assert m["silent_error_rate"] > 0.05
    assert m["abstention_recall"] == 0.0 and m["coverage"] == 1.0
    assert m["field_accuracy"] < 1.0


def test_cautious_safe_but_overabstains(gts):
    m = run(gts, "cautious")
    assert m["n_silent_errors"] == 0
    assert m["abstention_recall"] == 1.0
    assert m["abstention_precision"] < 1.0
    assert m["unnecessary_abstention_rate"] > 0.1
    assert m["coverage"] < 1.0 and m["field_accuracy"] == m["coverage"]


def test_ranking_on_silent_errors(gts):
    assert run(gts, "oracle")["silent_error_rate"] <= run(gts, "cautious")["silent_error_rate"] < \
        run(gts, "guesser")["silent_error_rate"]


def test_deterministic(gts):
    a = [r.to_dict() for r in simulate(gts, "guesser", seed=3)]
    b = [r.to_dict() for r in simulate(gts, "guesser", seed=3)]
    assert a == b


def test_unknown_kind():
    with pytest.raises(ValueError):
        simulate(toy_gt(), "psychic")


def test_cli_all(tmp_path):
    gp = tmp_path / "gt.jsonl"
    gp.write_text("\n".join(json.dumps(g.__dict__) for g in toy_gt()) + "\n")
    sim_main(["--gt", str(gp), "--kind", "all", "--out", str(tmp_path / "sim")])
    for k in ("oracle", "guesser", "cautious"):
        lines = (tmp_path / "sim" / f"{k}.jsonl").read_text().splitlines()
        assert len(lines) == 12 and json.loads(lines[0])["doc_id"] == "t0"
