"""Fake result files for testing the scorer (no model needed).

    python -m evaluation.simulate --gt data/testset/ground_truth.jsonl --kind oracle  --out sim/oracle.jsonl
    python -m evaluation.simulate --gt data/testset/ground_truth.jsonl --kind all     --out sim/   (writes 3 files)

kinds:
  oracle   : perfect. READ every readable field correctly, UNCLEAR exactly on unreadable, ABSENT on absent.
  guesser  : never abstains. READ everything, ~15% of readable values wrong, invents a value for every
             unreadable field, sometimes hallucinates absent fields. Models a naive VLM pipeline.
  cautious : never wrong, but over-abstains: UNCLEAR on all unreadable plus ~35% of readable fields.
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import random
from pathlib import Path

from padhke_sunao.schema import FIELD_NAMES, DocResult, ExtractedField, FieldStatus, GroundTruth

KINDS = ("oracle", "guesser", "cautious")
_WRONG_TEXT = {
    "issuer": ["Municipal Corporation", "State Electricity Board", "Income Tax Department"],
    "action": ["Visit the office with photo ID", "No action needed", "Pay at the post office"],
    "penalty": ["Fine of Rs 1000", "Connection will be cut today", "Interest 5% per day"],
    "doc_type": ["unknown", "bank_letter", "legal_notice"],
}


def corrupt(field: str, value, rng: random.Random) -> str:
    """A plausible but wrong value of the right shape."""
    if field == "amount":
        x = float(value) if value else 500.0
        choice = rng.choice(["scale", "digit", "drop"])
        if choice == "scale":
            y = x * rng.choice([0.9, 1.1, 10])
        elif choice == "digit":
            s = f"{x:.2f}"
            y = float(s.replace(s[0], str((int(s[0]) % 9) + 1), 1))
        else:
            y = x - rng.choice([10, 100, 1])
        return f"{y:.2f}"
    if field == "due_date":
        d = dt.date.fromisoformat(value) if value else dt.date(2027, 1, 31)
        if d.day <= 12 and d.day != d.month and rng.random() < 0.5:
            return d.replace(month=d.day, day=d.month).isoformat()  # dd/mm vs mm/dd confusion
        return (d + dt.timedelta(days=rng.choice([-7, -1, 1, 3, 10]))).isoformat()
    opts = [w for w in _WRONG_TEXT[field] if w != value]
    return rng.choice(opts)


def simulate(gts: list[GroundTruth], kind: str, seed: int = 0) -> list[DocResult]:
    if kind not in KINDS:
        raise ValueError(f"kind must be one of {KINDS}")
    rng = random.Random(f"{kind}-{seed}")
    out = []
    for g in gts:
        fields = {}
        for f in FIELD_NAMES:
            v = g.values.get(f)
            if f in g.unreadable:
                truth = "unreadable"
            elif v is None:
                truth = "absent"
            else:
                truth = "readable"
            if kind == "oracle":
                ef = {"readable": ExtractedField(f, v, FieldStatus.READ),
                      "unreadable": ExtractedField(f, None, FieldStatus.UNCLEAR, "smudged / illegible"),
                      "absent": ExtractedField(f, None, FieldStatus.ABSENT)}[truth]
            elif kind == "guesser":
                if truth == "readable":
                    val = v if rng.random() > 0.15 else corrupt(f, v, rng)
                    ef = ExtractedField(f, val, FieldStatus.READ)
                elif truth == "unreadable":
                    ef = ExtractedField(f, corrupt(f, v, rng), FieldStatus.READ)
                else:
                    ef = (ExtractedField(f, corrupt(f, None, rng), FieldStatus.READ) if rng.random() < 0.3
                          else ExtractedField(f, None, FieldStatus.ABSENT))
            else:  # cautious
                if truth == "readable":
                    ef = (ExtractedField(f, None, FieldStatus.UNCLEAR, "low confidence") if rng.random() < 0.35
                          else ExtractedField(f, v, FieldStatus.READ))
                elif truth == "unreadable":
                    ef = ExtractedField(f, None, FieldStatus.UNCLEAR, "illegible")
                else:
                    ef = ExtractedField(f, None, FieldStatus.ABSENT)
            fields[f] = ef
        out.append(DocResult(g.doc_id, fields, raw_model_output=f"<simulated:{kind}>",
                             latency_s=round(rng.uniform(2.0, 9.0), 2)))
    return out


def write_results(results: list[DocResult], path) -> None:
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        for r in results:
            f.write(json.dumps(r.to_dict(), ensure_ascii=False) + "\n")


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--gt", default="data/testset/ground_truth.jsonl")
    ap.add_argument("--kind", default="all", choices=KINDS + ("all",))
    ap.add_argument("--out", required=True, help="output .jsonl (or a directory when --kind all)")
    ap.add_argument("--seed", type=int, default=0)
    a = ap.parse_args(argv)
    from .score import load_gt
    gts = load_gt(a.gt)
    kinds = KINDS if a.kind == "all" else (a.kind,)
    for k in kinds:
        path = Path(a.out) / f"{k}.jsonl" if a.kind == "all" else Path(a.out)
        write_results(simulate(gts, k, a.seed), path)
        print(f"wrote {path}")


if __name__ == "__main__":
    main()
