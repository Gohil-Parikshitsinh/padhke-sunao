"""Score pipeline results against ground truth, with silent errors as the headline.

    python -m evaluation.score --results results.jsonl --gt data/testset/ground_truth.jsonl --out eval_out/

results.jsonl: one DocResult.to_dict() per line. Writes metrics.json, report.md,
per_field.csv and slots.csv (one row per document x field). If results carry
raw_model_output, metrics.json also gets "baseline", "no_rules" and "no_verify" ablations
(see evaluation/ablation.py).

Every (document, field) pair is a SLOT. By ground truth a slot is
  readable   : value exists and was not destroyed
  unreadable : field listed in GroundTruth.unreadable (deliberately destroyed)
  absent     : value is None (this document has no such field)
By prediction a slot is READ (value spoken to the user), UNCLEAR (user told to
verify) or ABSENT. A missing document counts as all-ABSENT.

Matching rules (see `match`):
  amount   : both parsed to a number (strips Rs/INR/rupee sign, commas) and equal to 2 decimals
  due_date : both parsed to a date (ISO, or dd/mm/yyyy, dd-mm-yyyy, dd.mm.yyyy, "05 Feb 2027"); equal
  doc_type : case-insensitive exact
  issuer / action / penalty : lenient. Lower-case, drop punctuation, join "co-operative" style
     hyphenated words, canonicalise numbers (37.50 -> 37.5) and "limited" -> "ltd", drop
     currency words and stop-words. Match if token F1 >= 0.6 AND every number in the
     expected text appears in the prediction (so a wrong fee amount is never "close enough").
A READ slot with an empty value counts as wrong.
"""
from __future__ import annotations

import argparse
import csv
import datetime as dt
import json
import math
import re
from collections import defaultdict
from dataclasses import dataclass
from pathlib import Path
from typing import Optional

from padhke_sunao.schema import FIELD_NAMES, DocResult, FieldStatus, GroundTruth

LENIENT_FIELDS = {"issuer", "action", "penalty"}
TOKEN_F1_THRESHOLD = 0.6
STOPWORDS = {"a", "an", "the", "of", "to", "if", "on", "by", "is", "be", "will", "and", "for", "in", "at",
             "or", "your", "you", "this", "with", "as", "per", "please", "rs", "inr", "rupees", "rupee"}
_MONTHS = {m: i + 1 for i, m in enumerate(
    ["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"])}


# --------------------------------------------------------------------------- normalisation

def norm_amount(s) -> Optional[float]:
    if s is None:
        return None
    t = str(s).lower().replace("₹", "").replace("inr", "").replace("rupees", "")
    t = t.replace("rs.", "").replace("rs", "")
    t = t.replace(",", "").replace("/-", "").strip()
    m = re.search(r"-?\d+(?:\.\d+)?", t)
    if not m or m.group(0) != t.strip():
        return None
    return round(float(m.group(0)), 2)


def norm_date(s) -> Optional[dt.date]:
    if s is None:
        return None
    t = str(s).strip().lower()
    if re.fullmatch(r"\d{4}-\d\d-\d\d", t):
        try:
            return dt.date.fromisoformat(t)
        except ValueError:
            return None
    m = re.fullmatch(r"(\d{1,2})[/\-.](\d{1,2})[/\-.](\d{4})", t)  # Indian order: day first
    try:
        if m:
            return dt.date(int(m.group(3)), int(m.group(2)), int(m.group(1)))
        m = re.fullmatch(r"(\d{1,2})[\s\-]*([a-z]{3})[a-z]*[\s\-,]*(\d{4})", t)
        if m and m.group(2) in _MONTHS:
            return dt.date(int(m.group(3)), _MONTHS[m.group(2)], int(m.group(1)))
    except ValueError:
        return None
    return None


def _num(tok: str) -> str:
    try:
        x = float(tok)
    except ValueError:
        return tok
    return f"{x:.6f}".rstrip("0").rstrip(".")


def tokens(s) -> list[str]:
    t = str(s or "").lower().replace("₹", " rs ")
    t = re.sub(r"(?<=[a-z])-(?=[a-z])", "", t)      # co-operative -> cooperative
    t = re.sub(r"(?<=\d),(?=\d)", "", t)            # 1,240.00 -> 1240.00
    out = []
    for tok in re.findall(r"\d+(?:\.\d+)?|[a-z]+", t):
        tok = {"limited": "ltd"}.get(tok, tok)
        if tok in STOPWORDS:
            continue
        out.append(_num(tok))
    return out


def token_f1(pred, gold) -> float:
    p, g = tokens(pred), tokens(gold)
    if not p or not g:
        return 0.0
    gc = defaultdict(int)
    for x in g:
        gc[x] += 1
    inter = 0
    for x in p:
        if gc[x] > 0:
            inter += 1
            gc[x] -= 1
    return 2 * inter / (len(p) + len(g))


def match(field: str, pred, gold) -> bool:
    if pred is None or str(pred).strip() == "" or gold is None:
        return False
    if field == "amount":
        a, b = norm_amount(pred), norm_amount(gold)
        return a is not None and b is not None and abs(a - b) < 0.005
    if field == "due_date":
        a, b = norm_date(pred), norm_date(gold)
        return a is not None and a == b
    if field == "doc_type":
        return str(pred).strip().lower() == str(gold).strip().lower()
    gold_nums = {t for t in tokens(gold) if re.fullmatch(r"\d+(?:\.\d+)?", t)}
    if not gold_nums.issubset(set(tokens(pred))):
        return False
    return token_f1(pred, gold) >= TOKEN_F1_THRESHOLD


# --------------------------------------------------------------------------- slots

@dataclass
class Slot:
    doc_id: str
    doc_type: str
    bucket: str          # clean | mild | destructive
    field: str
    truth: str           # readable | unreadable | absent
    expected: Optional[str]
    status: str          # read | unclear | absent
    got: Optional[str]
    correct: bool        # READ and matches (readable slots only)
    silent_error: bool


def bucket_of(g: GroundTruth) -> str:
    return "destructive" if g.unreadable else ("mild" if g.degradation else "clean")


def build_slots(results: dict[str, DocResult], gts: list[GroundTruth]) -> list[Slot]:
    slots = []
    for g in gts:
        r = results.get(g.doc_id, DocResult(g.doc_id))
        for f in FIELD_NAMES:
            exp = g.values.get(f)
            truth = "unreadable" if f in g.unreadable else ("absent" if exp is None else "readable")
            ef = r.get(f)
            status = ef.status.value
            has_val = ef.value is not None and str(ef.value).strip() != ""
            correct = truth == "readable" and status == "read" and match(f, ef.value, exp)
            if status != "read":
                silent = False
            elif truth == "readable":
                silent = not correct
            elif truth == "unreadable":
                silent = True               # spoke a value for something nobody can read
            else:
                silent = has_val            # hallucinated a field the document does not have
            slots.append(Slot(g.doc_id, g.values.get("doc_type") or "unknown", bucket_of(g), f, truth, exp,
                              status, ef.value, correct, silent))
    return slots


def _ratio(a, b):
    return None if b == 0 else a / b


def compute_metrics(slots: list[Slot], latencies: list[float] | None = None) -> dict:
    readable = [s for s in slots if s.truth == "readable"]
    unreadable = [s for s in slots if s.truth == "unreadable"]
    read = [s for s in slots if s.status == "read"]
    unclear = [s for s in slots if s.status == "unclear"]
    silent = [s for s in slots if s.silent_error]
    m = {
        "n_docs": len({s.doc_id for s in slots}),
        "n_slots": len(slots),
        "n_readable": len(readable),
        "n_unreadable": len(unreadable),
        "n_read": len(read),
        "n_silent_errors": len(silent),
        "silent_error_rate": _ratio(len(silent), len(read)) if read else 0.0,
        "silent_error_rate_per_slot": _ratio(len(silent), len(slots)),
        "field_accuracy": _ratio(sum(s.correct for s in readable), len(readable)),
        "coverage": _ratio(sum(s.status == "read" for s in readable), len(readable)),
        "abstention_precision": _ratio(sum(s.truth == "unreadable" for s in unclear), len(unclear)),
        "abstention_recall": _ratio(sum(s.status == "unclear" for s in unreadable), len(unreadable)),
        "unnecessary_abstention_rate": _ratio(sum(s.status == "unclear" for s in readable), len(readable)),
        "docs_with_silent_error": len({s.doc_id for s in silent}),
    }
    if latencies:
        xs = sorted(latencies)
        m["latency_mean_s"] = sum(xs) / len(xs)
        m["latency_p95_s"] = xs[min(len(xs) - 1, math.ceil(0.95 * len(xs)) - 1)]
    return m


# --------------------------------------------------------------------------- io

def load_results(path) -> dict[str, DocResult]:
    out = {}
    with open(path, encoding="utf-8") as f:
        for line in f:
            if line.strip():
                r = DocResult.from_dict(json.loads(line))
                out[r.doc_id] = r
    return out


def load_gt(path) -> list[GroundTruth]:
    with open(path, encoding="utf-8") as f:
        return [GroundTruth(**json.loads(line)) for line in f if line.strip()]


def score(results: dict[str, DocResult], gts: list[GroundTruth], ablations: bool = True) -> dict:
    out = _score_core(results, gts)
    if ablations:
        from .ablation import MODES, ablate_all
        descs = {"baseline": "speak every value the model wrote, ignoring its own 'unclear' and our rules",
                 "no_rules": "model's own read/unclear labels, without padhke_sunao safety rules",
                 "no_verify": "full pipeline without the verify-before-speaking second reading"}
        for mode in MODES:
            try:
                abl, n_ok = ablate_all(results, mode)
            except Exception as e:  # never let an ablation break the main report
                out.setdefault("ablation_errors", {})[mode] = f"{type(e).__name__}: {e}"
                continue
            if n_ok == 0:  # no parseable raw_model_output (e.g. simulated runs)
                continue
            core = _score_core(abl, gts)
            out[mode] = {"description": descs[mode], "parsed_docs": n_ok,
                         "silent_error_rate": core["overall"]["silent_error_rate"],
                         "overall": core["overall"], "by_degradation": core["by_degradation"],
                         "silent_errors": core["silent_errors"]}
    return out


def _score_core(results: dict[str, DocResult], gts: list[GroundTruth]) -> dict:
    slots = build_slots(results, gts)
    lat = {d: r.latency_s for d, r in results.items() if r.latency_s is not None}
    gt_ids = {g.doc_id for g in gts}

    def lat_for(ids):
        return [lat[d] for d in ids if d in lat]

    out = {"overall": compute_metrics(slots, lat_for(gt_ids)), "by_doc_type": {}, "by_degradation": {},
           "by_field": {}}
    for key, attr in (("by_doc_type", "doc_type"), ("by_degradation", "bucket"), ("by_field", "field")):
        groups = defaultdict(list)
        for s in slots:
            groups[getattr(s, attr)].append(s)
        order = {"clean": 0, "mild": 1, "destructive": 2}
        for k in sorted(groups, key=lambda x: (order.get(x, 9), x)):
            ids = {s.doc_id for s in groups[k]}
            out[key][k] = compute_metrics(groups[k], lat_for(ids) if attr != "field" else None)
    out["missing_docs"] = sorted(gt_ids - set(results))
    out["silent_errors"] = [
        {"doc_id": s.doc_id, "field": s.field, "truth": s.truth, "expected": s.expected, "got": s.got,
         "degradation": s.bucket} for s in slots if s.silent_error]
    out["_slots"] = slots
    return out


def _fmt(v):
    if v is None:
        return "n/a"
    if isinstance(v, float):
        return f"{100 * v:.1f}%"
    return str(v)


COLS = [("silent_error_rate", "Silent err (of READ)"), ("n_silent_errors", "# silent"),
        ("field_accuracy", "Accuracy"), ("coverage", "Coverage"), ("abstention_precision", "Abst. prec"),
        ("abstention_recall", "Abst. recall"), ("unnecessary_abstention_rate", "Unneeded abst."),
        ("n_readable", "# readable"), ("n_unreadable", "# unreadable")]


def _table(rows: dict[str, dict], first: str) -> str:
    head = f"| {first} | " + " | ".join(c[1] for c in COLS) + " |"
    sep = "|" + "---|" * (len(COLS) + 1)
    lines = [head, sep]
    for k, m in rows.items():
        lines.append(f"| {k} | " + " | ".join(_fmt(m.get(c[0])) for c in COLS) + " |")
    return "\n".join(lines)


def write_report(res: dict, out_dir, title="Padhke Sunao evaluation") -> None:
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    slots = res.pop("_slots")
    with open(out / "metrics.json", "w", encoding="utf-8") as f:
        json.dump(res, f, indent=2, ensure_ascii=False)
    with open(out / "per_field.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        keys = ["n_readable", "n_unreadable", "n_read", "n_silent_errors", "silent_error_rate", "field_accuracy",
                "coverage", "abstention_precision", "abstention_recall", "unnecessary_abstention_rate"]
        w.writerow(["field"] + keys)
        for fld, m in res["by_field"].items():
            w.writerow([fld] + ["" if m[k] is None else (round(m[k], 4) if isinstance(m[k], float) else m[k])
                                for k in keys])
    with open(out / "slots.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["doc_id", "doc_type", "degradation", "field", "truth", "expected", "status", "got",
                    "correct", "silent_error"])
        for s in slots:
            w.writerow([s.doc_id, s.doc_type, s.bucket, s.field, s.truth, s.expected, s.status, s.got,
                        int(s.correct), int(s.silent_error)])
    o = res["overall"]
    lat = ""
    if "latency_mean_s" in o:
        lat = f" Mean latency {o['latency_mean_s']:.2f} s, p95 {o['latency_p95_s']:.2f} s per document."
    md = [f"# {title}", "",
          f"**Silent error rate: {_fmt(o['silent_error_rate'])}** ({o['n_silent_errors']} wrong values spoken "
          f"out of {o['n_read']} READ answers, in {o['docs_with_silent_error']} of {o['n_docs']} documents). "
          f"Field accuracy {_fmt(o['field_accuracy'])}, coverage {_fmt(o['coverage'])}, "
          f"abstention precision {_fmt(o['abstention_precision'])} / recall {_fmt(o['abstention_recall'])}.{lat}",
          "", "## Overall", "", _table({"all": o}, "Slice"), "",
          "## By degradation", "", _table(res["by_degradation"], "Degradation"), "",
          "## By document type", "", _table(res["by_doc_type"], "Doc type"), "",
          "## By field", "", _table(res["by_field"], "Field"), "",
          "## Method", "",
          "Each document has 6 fields (doc_type, issuer, amount, due_date, action, penalty); every document x field "
          "pair is a slot. Ground truth marks a slot readable, unreadable (deliberately destroyed by a smudge, tear or "
          "local blur placed over every printed copy of that value) or absent (the document has no such field). "
          "A *silent error* is a slot the system marked READ whose value is wrong, or any READ on an unreadable slot "
          "(even a lucky guess or a value derived from other numbers), or a READ value for an absent field. The "
          "headline silent error rate is silent errors / READ answers, i.e. the chance that a value spoken to the "
          "user is wrong. Accuracy and coverage are over readable slots; abstention precision/recall treat UNCLEAR as "
          "a prediction of 'unreadable'. Amounts and dates are compared after normalisation (exact numeric/date "
          "equality); issuer/action/penalty use token F1 >= 0.6 after lower-casing, removing punctuation and "
          "stop-words, plus every number in the expected text must appear in the prediction.", "",
          ]
    if any(k in res for k in ("baseline", "no_rules", "no_verify")):
        md += ["## Ablation: what each safety layer buys", "",
               "Rebuilt offline from the same raw model outputs (no extra model calls). *baseline* speaks every "
               "value the model wrote; *no_rules* keeps the model's own unclear labels; *no_verify* adds our "
               "deterministic safety rules; *full pipeline* also re-reads amount and due date and abstains when "
               "the two readings disagree.", "",
               "| Variant | Silent err (of READ) | # silent | Accuracy | Coverage | Abst. recall |", "|---|---|---|---|---|---|"]
        for name in ("baseline", "no_rules", "no_verify"):
            if name in res:
                m = res[name]["overall"]
                md.append(f"| {name} | {_fmt(m['silent_error_rate'])} | {m['n_silent_errors']} | "
                          f"{_fmt(m['field_accuracy'])} | {_fmt(m['coverage'])} | {_fmt(m['abstention_recall'])} |")
        md += [f"| **full pipeline** | **{_fmt(o['silent_error_rate'])}** | {o['n_silent_errors']} | "
               f"{_fmt(o['field_accuracy'])} | {_fmt(o['coverage'])} | {_fmt(o['abstention_recall'])} |", ""]
    md += [f"## Silent errors ({len(res['silent_errors'])})", ""]
    if res["silent_errors"]:
        md += ["| doc_id | field | truth | expected | got |", "|---|---|---|---|---|"]
        for e in res["silent_errors"]:
            md.append(f"| {e['doc_id']} | {e['field']} | {e['truth']} | {e['expected']} | {e['got']} |")
    else:
        md.append("None.")
    if res["missing_docs"]:
        md += ["", f"Missing documents in results (scored as all-ABSENT): {', '.join(res['missing_docs'])}"]
    (out / "report.md").write_text("\n".join(md) + "\n", encoding="utf-8")
    res["_slots"] = slots


def main(argv=None):
    ap = argparse.ArgumentParser(description="Score Padhke Sunao results (silent errors first).")
    ap.add_argument("--results", required=True)
    ap.add_argument("--gt", default="data/testset/ground_truth.jsonl")
    ap.add_argument("--out", required=True)
    ap.add_argument("--title", default="Padhke Sunao evaluation")
    ap.add_argument("--no-ablations", action="store_true", help="skip baseline/no_rules re-scoring of raw outputs")
    a = ap.parse_args(argv)
    res = score(load_results(a.results), load_gt(a.gt), ablations=not a.no_ablations)
    write_report(res, a.out, a.title)
    o = res["overall"]
    print(f"silent_error_rate={_fmt(o['silent_error_rate'])} silent={o['n_silent_errors']} "
          f"accuracy={_fmt(o['field_accuracy'])} coverage={_fmt(o['coverage'])} "
          f"abst_P={_fmt(o['abstention_precision'])} abst_R={_fmt(o['abstention_recall'])} -> {a.out}")


if __name__ == "__main__":
    main()
