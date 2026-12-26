"""Offline ablations rebuilt from each result's raw_model_output (no GPU, no new model calls).

  baseline : "speak whatever the model says". Every value the model wrote is treated as READ,
             even if the model itself said unclear. This is a naive VLM-to-speech pipeline.
  no_rules : the model's own read/unclear/absent labels, parsed and normalised by TL-1's parser,
             WITHOUT padhke_sunao.rules.apply_safety_rules.
  no_verify: the full pipeline WITHOUT TL-1's "verify before speaking" second reading: fields demoted only by
             verification are restored from the verification record stored in raw_model_output
             (padhke_sunao.verify.undo_verification). Docs without a record are unchanged.
The full pipeline (= the results file itself) adds the safety rules on top of no_rules, then verification.
"""
from __future__ import annotations

from padhke_sunao.schema import DocResult, ExtractedField, FieldStatus

MODES = ("baseline", "no_rules", "no_verify")


def _parse(doc_id: str, raw):
    from padhke_sunao.parser import _extract_json, parse_model_output  # TL-1's parser, lazy import
    try:
        ok = raw is not None and _extract_json(raw) is not None
    except Exception:
        ok = False
    return parse_model_output(doc_id, raw or ""), ok


def ablate(result: DocResult, mode: str) -> tuple[DocResult, bool]:
    """Returns (ablated DocResult, parsed_ok). parsed_ok False -> raw output unusable."""
    if mode not in MODES:
        raise ValueError(mode)
    if mode == "no_verify":
        from padhke_sunao.verify import undo_verification  # TL-1, lazy import
        return undo_verification(result)
    parsed, ok = _parse(result.doc_id, result.raw_model_output)
    if mode == "baseline":
        fields = {}
        for name, f in parsed.fields.items():
            has = f.value is not None and str(f.value).strip() != ""
            fields[name] = ExtractedField(name, f.value if has else None,
                                          FieldStatus.READ if has else FieldStatus.ABSENT, f.reason)
        parsed = DocResult(result.doc_id, fields)
    parsed.raw_model_output = result.raw_model_output
    parsed.latency_s = result.latency_s
    return parsed, ok


def ablate_all(results: dict[str, DocResult], mode: str) -> tuple[dict[str, DocResult], int]:
    out, n_ok = {}, 0
    for doc_id, r in results.items():
        a, ok = ablate(r, mode)
        out[doc_id] = a
        n_ok += ok
    return out, n_ok
