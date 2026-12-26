"""Fill {{PLACEHOLDERS}} in docs/writeup.md from the real metrics.json (and run_info.json) -> docs/writeup_final.md.

    python docs/fill_writeup.py --metrics data/kaggle_results/metrics.json
    python docs/fill_writeup.py --metrics data/kaggle_results/metrics.json --run-info data/kaggle_results/run_info.json --strict

Placeholder syntax: {{NAME}} or {{NAME|fmt}} where fmt is pct (0.123 -> 12.3%), pct0 (12%), int, f1, f2, f3, raw.
NAME is looked up, in order:
  1. ALIASES[NAME]: candidate dotted key paths in metrics.json / run_info.json (first one found wins);
  2. the dotted path NAME.lower() itself (e.g. {{by_split.clean.coverage|pct}});
  3. any nested key in metrics.json whose leaf name equals NAME.lower() (only if unambiguous).
Unknown placeholders are left as-is and listed; --strict makes that an error (exit 1).
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any, Optional

HERE = Path(__file__).resolve().parent
PLACEHOLDER = re.compile(r"\{\{\s*([A-Za-z0-9_.]+)\s*(?:\|\s*([a-z0-9]+)\s*)?\}\}")

# Candidate key paths per placeholder. Paths starting with "run." are read from run_info.json.
ALIASES: dict[str, list[str]] = {
    "N_DOCS": ["n_docs", "num_docs", "overall.n_docs", "counts.docs"],
    "N_FIELDS": ["n_fields", "num_fields", "overall.n_fields", "counts.fields"],
    "COVERAGE": ["coverage", "overall.coverage", "answered_rate"],
    "ACCURACY_WHEN_READ": ["accuracy_when_read", "selective_accuracy", "precision", "overall.accuracy_when_read",
                           "overall.selective_accuracy"],
    "SILENT_ERROR_RATE": ["silent_error_rate", "overall.silent_error_rate"],
    "SILENT_ERRORS": ["silent_errors", "n_silent_errors", "overall.silent_errors"],
    "ABSTENTION_RATE": ["abstention_rate", "unclear_rate", "overall.abstention_rate"],
    "UNREADABLE_CAUGHT": ["unreadable_recall", "abstention_recall", "destroyed_flagged_rate",
                          "overall.unreadable_recall"],
    "CLEAN_COVERAGE": ["by_split.clean.coverage", "clean.coverage"],
    "CLEAN_SILENT_ERROR_RATE": ["by_split.clean.silent_error_rate", "clean.silent_error_rate"],
    "MILD_COVERAGE": ["by_split.mild.coverage", "mild.coverage"],
    "MILD_SILENT_ERROR_RATE": ["by_split.mild.silent_error_rate", "mild.silent_error_rate"],
    "DESTRUCTIVE_COVERAGE": ["by_split.destructive.coverage", "destructive.coverage"],
    "DESTRUCTIVE_SILENT_ERROR_RATE": ["by_split.destructive.silent_error_rate", "destructive.silent_error_rate"],
    "BASELINE_SILENT_ERROR_RATE": ["baseline.silent_error_rate", "no_abstention.silent_error_rate",
                                   "baseline_silent_error_rate"],
    "SEC_PER_DOC": ["latency_s_mean", "mean_latency_s", "latency.mean_s", "sec_per_doc"],
    "GPU": ["run.gpu"],
    "MODEL_ID": ["run.model_id"],
    "QUANT": ["run.load_in_4bit"],
    "COMMIT": ["run.commit"],
}

FMT_DEFAULT = {
    "COVERAGE": "pct", "ACCURACY_WHEN_READ": "pct", "SILENT_ERROR_RATE": "pct", "ABSTENTION_RATE": "pct",
    "UNREADABLE_CAUGHT": "pct", "CLEAN_COVERAGE": "pct", "CLEAN_SILENT_ERROR_RATE": "pct", "MILD_COVERAGE": "pct",
    "MILD_SILENT_ERROR_RATE": "pct", "DESTRUCTIVE_COVERAGE": "pct", "DESTRUCTIVE_SILENT_ERROR_RATE": "pct",
    "BASELINE_SILENT_ERROR_RATE": "pct", "SEC_PER_DOC": "f1", "N_DOCS": "int", "N_FIELDS": "int",
    "SILENT_ERRORS": "int", "QUANT": "quant",
}

_MISSING = object()


def _get(d: Any, path: str) -> Any:
    cur = d
    for part in path.split("."):
        if isinstance(cur, dict) and part in cur:
            cur = cur[part]
        else:
            return _MISSING
    return cur


def _leaf_matches(d: Any, leaf: str, prefix: str = "") -> list[tuple[str, Any]]:
    out = []
    if isinstance(d, dict):
        for k, v in d.items():
            p = f"{prefix}{k}"
            if k == leaf and not isinstance(v, (dict, list)):
                out.append((p, v))
            out.extend(_leaf_matches(v, leaf, p + "."))
    return out


def lookup(name: str, metrics: dict, run_info: dict) -> Any:
    for path in ALIASES.get(name, []):
        src, p = (run_info, path[4:]) if path.startswith("run.") else (metrics, path)
        v = _get(src, p)
        if v is not _MISSING:
            return v
    v = _get(metrics, name.lower())
    if v is not _MISSING and not isinstance(v, (dict, list)):
        return v
    hits = _leaf_matches(metrics, name.lower())
    if len(hits) == 1:
        return hits[0][1]
    return _MISSING


def fmt(value: Any, how: Optional[str]) -> str:
    if value is None:
        return "n/a"
    if how == "quant":
        return "4-bit (bitsandbytes NF4)" if value else "16-bit"
    if isinstance(value, bool):
        return "yes" if value else "no"
    if isinstance(value, list):
        return ", ".join(str(v) for v in value)
    if how in (None, "raw") and isinstance(value, float):
        how = "f3" if abs(value) < 10 else "f1"
    try:
        if how == "pct":
            return f"{float(value) * 100:.1f}%"
        if how == "pct0":
            return f"{float(value) * 100:.0f}%"
        if how == "int":
            return f"{int(round(float(value)))}"
        if how in ("f1", "f2", "f3"):
            return f"{float(value):.{how[1]}f}"
    except (TypeError, ValueError):
        pass
    return str(value)


def fill(text: str, metrics: dict, run_info: Optional[dict] = None) -> tuple[str, list[str]]:
    run_info = run_info or {}
    missing: list[str] = []

    def rep(m: re.Match) -> str:
        name, how = m.group(1), m.group(2)
        v = lookup(name, metrics, run_info)
        if v is _MISSING:
            missing.append(name)
            return m.group(0)
        return fmt(v, how or FMT_DEFAULT.get(name))

    return PLACEHOLDER.sub(rep, text), sorted(set(missing))


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--metrics", required=True)
    ap.add_argument("--run-info", default=None, help="run_info.json (default: next to metrics.json if present)")
    ap.add_argument("--template", default=str(HERE / "writeup.md"))
    ap.add_argument("--out", default=str(HERE / "writeup_final.md"))
    ap.add_argument("--strict", action="store_true", help="fail if any placeholder is left unfilled")
    args = ap.parse_args(argv)

    metrics = json.loads(Path(args.metrics).read_text(encoding="utf-8"))
    ri_path = Path(args.run_info) if args.run_info else Path(args.metrics).with_name("run_info.json")
    run_info = json.loads(ri_path.read_text(encoding="utf-8")) if ri_path.exists() else {}
    if run_info.get("sample") or metrics.get("SAMPLE"):
        print("WARNING: these are SAMPLE (mock) numbers, not the real Patram run.", file=sys.stderr)

    text, missing = fill(Path(args.template).read_text(encoding="utf-8"), metrics, run_info)
    Path(args.out).write_text(text, encoding="utf-8")
    print(f"wrote {args.out}")
    if missing:
        print("unfilled placeholders: " + ", ".join(missing), file=sys.stderr)
        return 1 if args.strict else 0
    return 0


if __name__ == "__main__":
    sys.exit(main())
