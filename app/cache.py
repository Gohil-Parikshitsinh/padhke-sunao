"""Load a cached results directory (see app/batch.py for the layout). No GPU, no gradio import."""
from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional

from padhke_sunao.schema import FIELD_NAMES, DocResult, FieldStatus

from app.batch import GT_COPY, RESULTS, RUN_INFO, SUMMARIES, SUMMARIES_JSONL, read_jsonl

REPO_ROOT = Path(__file__).resolve().parent.parent
IMAGE_EXTS = (".jpg", ".jpeg", ".png", ".webp")
LANG_NAMES = {"gu": "Gujarati (ગુજરાતી)", "hi": "Hindi (हिन्दी)"}
FIELD_LABELS = {
    "doc_type": "What is it",
    "issuer": "Who sent it",
    "amount": "Amount",
    "due_date": "Last date",
    "action": "What to do",
    "penalty": "If you miss it",
}
DOC_TYPE_LABELS = {
    "electricity_bill": "Electricity bill",
    "bank_letter": "Bank letter",
    "scheme_notice": "Government scheme notice",
    "legal_notice": "Legal notice",
    "unknown": "Unknown document",
}


@dataclass
class DemoDoc:
    doc_id: str
    result: DocResult
    summaries: dict[str, str] = field(default_factory=dict)
    audio: dict[str, str] = field(default_factory=dict)      # lang -> wav path
    image: Optional[str] = None
    degradation: Optional[str] = None
    unreadable: list[str] = field(default_factory=list)

    @property
    def n_unclear(self) -> int:
        return sum(1 for f in self.result.fields.values() if f.status is FieldStatus.UNCLEAR)

    @property
    def doc_type(self) -> str:
        f = self.result.get("doc_type")
        return f.value if f.status is FieldStatus.READ and f.value else "unknown"

    @property
    def title(self) -> str:
        label = DOC_TYPE_LABELS.get(self.doc_type, self.doc_type)
        tag = f" - {self.n_unclear} unclear" if self.n_unclear else ""
        return f"{self.doc_id}: {label}{tag}"

    def field_rows(self) -> list[dict]:
        rows = []
        for name in FIELD_NAMES:
            f = self.result.get(name)
            if f.status is FieldStatus.ABSENT:
                continue
            value = f.value
            if name == "doc_type" and value:
                value = DOC_TYPE_LABELS.get(value, value)
            if name == "amount" and value:
                value = f"Rs {value}"
            rows.append(
                {
                    "name": name,
                    "label": FIELD_LABELS.get(name, name),
                    "value": value if f.status is FieldStatus.READ else None,
                    "status": f.status.value,
                    "reason": f.reason,
                }
            )
        return rows


@dataclass
class Cache:
    root: Path
    docs: list[DemoDoc]
    metrics: dict
    run_info: dict
    report_md: str = ""

    @property
    def is_sample(self) -> bool:
        return bool(self.run_info.get("sample")) or "sample" in self.root.name.lower()

    def by_id(self, doc_id: str) -> DemoDoc:
        for d in self.docs:
            if d.doc_id == doc_id:
                return d
        raise KeyError(doc_id)


def _find_image(root: Path, doc_id: str, gt_row: Optional[dict]) -> Optional[str]:
    for ext in IMAGE_EXTS:
        p = root / "images" / f"{doc_id}{ext}"
        if p.exists():
            return str(p)
    if gt_row and gt_row.get("image_path"):
        for base in (root, REPO_ROOT):
            p = base / gt_row["image_path"]
            if p.exists():
                return str(p)
    return None


def load_cache(results_dir: str | Path) -> Cache:
    root = Path(results_dir)
    if not (root / RESULTS).exists():
        raise FileNotFoundError(
            f"No {RESULTS} in {root}. Unzip padhke_results.zip from Kaggle into this folder, "
            f"or try the sample: python -m app.demo --results data/kaggle_results_sample"
        )
    results = [DocResult.from_dict(d) for d in read_jsonl(root / RESULTS)]
    # Last write wins if a doc appears twice.
    by_id = {r.doc_id: r for r in results}

    summaries: dict[str, dict] = {}
    if (root / SUMMARIES).exists():
        summaries = json.loads((root / SUMMARIES).read_text(encoding="utf-8"))
    else:
        for row in read_jsonl(root / SUMMARIES_JSONL):
            summaries[row["doc_id"]] = row.get("summaries", {})

    gt_rows = {r["doc_id"]: r for r in read_jsonl(root / GT_COPY)}

    def _json(name):
        p = root / name
        return json.loads(p.read_text(encoding="utf-8")) if p.exists() else {}

    docs = []
    for doc_id, res in by_id.items():
        audio = {}
        for lang in ("gu", "hi"):
            p = root / "audio" / f"{doc_id}_{lang}.wav"
            if p.exists():
                audio[lang] = str(p)
        gt = gt_rows.get(doc_id)
        docs.append(
            DemoDoc(
                doc_id=doc_id,
                result=res,
                summaries=summaries.get(doc_id, {}),
                audio=audio,
                image=_find_image(root, doc_id, gt),
                degradation=(gt or {}).get("degradation"),
                unreadable=list((gt or {}).get("unreadable") or []),
            )
        )
    # Docs with audio first (the demo subset), then by id.
    docs.sort(key=lambda d: (not d.audio, d.doc_id))
    report = (root / "report.md").read_text(encoding="utf-8") if (root / "report.md").exists() else ""
    return Cache(root, docs, _json("metrics.json"), _json(RUN_INFO), report)
