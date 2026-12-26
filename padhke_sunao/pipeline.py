"""End-to-end: photo -> Patram -> parse -> safety rules -> spoken summaries. Never raises on model failure."""
from __future__ import annotations

import logging
import time
from dataclasses import dataclass
from datetime import date
from pathlib import Path

from padhke_sunao.parser import parse_model_output
from padhke_sunao.patram_client import PatramClient
from padhke_sunao.prompt import build_extraction_prompt
from padhke_sunao.rules import apply_safety_rules
from padhke_sunao.schema import FIELD_NAMES, DocResult, ExtractedField, FieldStatus
from padhke_sunao.templates import render_summary

log = logging.getLogger(__name__)


@dataclass
class PipelineOutput:
    result: DocResult
    summaries: dict[str, str]


def run_document(
    image_path: str,
    client: PatramClient,
    langs: tuple[str, ...] = ("gu", "hi"),
    today: date | None = None,
    doc_id: str | None = None,
) -> PipelineOutput:
    """Run one document. result.latency_s = wall time for the whole pipeline (model call dominates)."""
    today = today or date.today()
    doc_id = doc_id or Path(image_path).stem
    t0 = time.perf_counter()
    try:
        raw = client.generate(image_path, build_extraction_prompt())
        result = parse_model_output(doc_id, raw)
    except Exception as e:  # model/backend failure must become "unclear", never a crash or a guess
        log.exception("model call failed for %s", image_path)
        raw = None
        reason = f"model call failed: {type(e).__name__}: {e}"[:200]
        result = DocResult(doc_id, {n: ExtractedField(n, None, FieldStatus.UNCLEAR, reason) for n in FIELD_NAMES})
    result = apply_safety_rules(result, today)
    result.raw_model_output = raw
    summaries = {lang: render_summary(result, lang) for lang in langs}
    result.latency_s = round(time.perf_counter() - t0, 4)
    return PipelineOutput(result, summaries)
