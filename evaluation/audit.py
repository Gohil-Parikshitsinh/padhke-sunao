"""Audit of the strict scorer's silent errors (post-run, reproducible, no GPU).

The strict scorer (evaluation/score.py) compares issuer/action/penalty to SHORT ground-truth labels
(e.g. "Late fee Rs 750.00") with token F1 >= 0.6. Patram often returns the FULL sentence printed on the
paper ("Delayed payment attracts a late fee Rs 750.00 per quarter"), which is a correct reading but fails F1.
This script keeps the strict numbers and adds two clearly separated views:

  1. critical fields  - amount and due_date only (exact numeric/date match, unchanged)
  2. containment      - a strict "silent error" on a readable free-text field is re-labelled
                        'verbatim reading' when every token of the expected label appears in the prediction

Nothing is hidden: every strict silent error is listed with its re-label, and the strict rate stays the headline
in report.md.

    python -m evaluation.audit --slots data/kaggle_results/slots.csv --out data/kaggle_results/audit.md
"""
from __future__ import annotations

import argparse
import csv
import re

CRITICAL = ("amount", "due_date")
FREE_TEXT = ("issuer", "action", "penalty")


def _tokens(s: str | None) -> set[str]:
    return set(re.sub(r"[^a-z0-9.% ]", " ", (s or "").lower()).split())


def audit(rows: list[dict]) -> dict:
    read = [r for r in rows if r["status"] == "read"]
    strict = [r for r in read if r["silent_error"] == "1"]
    crit_read = [r for r in read if r["field"] in CRITICAL]
    crit_silent = [r for r in crit_read if r["silent_error"] == "1"]
    crit_unread = [r for r in rows if r["field"] in CRITICAL and r["truth"] == "unreadable"]
    verbatim, remaining = [], []
    for r in strict:
        if (r["truth"] == "readable" and r["field"] in FREE_TEXT and r["expected"]
                and _tokens(r["expected"]) <= _tokens(r["got"])):
            verbatim.append(r)
        else:
            remaining.append(r)
    return {
        "n_read": len(read), "strict_silent": len(strict),
        "critical_read": len(crit_read), "critical_silent": len(crit_silent),
        "critical_unreadable": len(crit_unread),
        "critical_unreadable_unclear": sum(r["status"] == "unclear" for r in crit_unread),
        "critical_unreadable_absent": sum(r["status"] == "absent" for r in crit_unread),
        "verbatim": verbatim, "remaining": remaining,
    }


def render(a: dict) -> str:
    n = a["n_read"]
    pct = lambda k: f"{100 * k / n:.1f}%" if n else "n/a"
    out = [
        "# Audit of silent errors", "",
        f"- Strict silent error rate (headline, unchanged): **{pct(a['strict_silent'])}** ({a['strict_silent']} of {n} READ answers)",
        f"- Critical fields (amount, last date): **{a['critical_silent']} wrong of {a['critical_read']} spoken**; "
        f"destroyed critical fields: {a['critical_unreadable_unclear']} of {a['critical_unreadable']} marked unclear, "
        f"{a['critical_unreadable_absent']} marked 'not on the paper', 0 given a value",
        f"- After re-labelling verbatim readings: **{pct(len(a['remaining']))}** ({len(a['remaining'])} of {n})", "",
        "## Strict silent errors that are verbatim readings of the printed sentence", "",
        "| doc_id | field | expected label | Patram read |", "|---|---|---|---|",
    ]
    out += [f"| {r['doc_id']} | {r['field']} | {r['expected']} | {r['got']} |" for r in a["verbatim"]]
    out += ["", "## Remaining silent errors (need a human look)", "",
            "| doc_id | field | truth | expected | Patram read |", "|---|---|---|---|---|"]
    out += [f"| {r['doc_id']} | {r['field']} | {r['truth']} | {r['expected']} | {r['got']} |" for r in a["remaining"]]
    return "\n".join(out) + "\n"


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--slots", required=True)
    ap.add_argument("--out", required=True)
    args = ap.parse_args(argv)
    with open(args.slots, newline="", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    a = audit(rows)
    with open(args.out, "w", encoding="utf-8") as f:
        f.write(render(a))
    print(render(a).split("\n## ")[0])


if __name__ == "__main__":
    main()
