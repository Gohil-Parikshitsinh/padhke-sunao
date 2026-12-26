"""Optional readability audit of the test set with Tesseract OCR (independent of Patram).

    python -m datagen.audit --gt data/testset/ground_truth.jsonl

For amount and due_date (exact strings), checks that every READABLE value is found by
OCR and every UNREADABLE value is NOT found. Tesseract is weaker than a VLM, so a
miss on a readable field is a warning, while a hit on an unreadable field is a bug
in the degradation. Skips (exit 0) when the tesseract binary is not installed.
Not used by tests (Kaggle may lack tesseract).
"""
from __future__ import annotations

import argparse
import datetime as dt
import re
import shutil
import subprocess
import sys

from .generate import load_ground_truth
from .templates import MONTHS, inr


def _variants(field, value):
    if field == "amount":
        x = float(value)
        return {inr(x, ""), inr(x, "").split(".")[0] + "."}  # 1,067.00 ; tolerate lost decimals
    d = dt.date.fromisoformat(value)
    return {f"{d:%d/%m/%Y}", f"{d:%d-%m-%Y}", f"{d:%d.%m.%Y}", f"{d.day:02d} {MONTHS[d.month - 1]} {d.year}"}


def ocr(path: str) -> str:
    out = subprocess.run(["tesseract", path, "-", "--psm", "3"], capture_output=True, text=True, timeout=120)
    return re.sub(r"[ \t]+", " ", out.stdout)


def audit(gt_path: str) -> int:
    rows, bugs, warns = [], 0, 0
    for g in load_ground_truth(gt_path):
        text = ocr(g.image_path)
        for f in ("amount", "due_date"):
            v = g.values.get(f)
            if v is None:
                continue
            found = any(s in text for s in _variants(f, v))
            if f in g.unreadable and found:
                bugs += 1
                rows.append(f"BUG   {g.doc_id} {f}={v} is marked unreadable but OCR found it")
            elif f not in g.unreadable and not found:
                warns += 1
                rows.append(f"warn  {g.doc_id} {f}={v} readable but OCR missed it ({g.degradation or 'clean'})")
    print("\n".join(rows))
    print(f"audit: {bugs} unreadable-but-found bugs, {warns} readable-but-missed warnings")
    return bugs


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--gt", default="data/testset/ground_truth.jsonl")
    a = ap.parse_args(argv)
    if not shutil.which("tesseract"):
        print("tesseract not installed; audit skipped")
        return 0
    return 1 if audit(a.gt) else 0


if __name__ == "__main__":
    sys.exit(main())
