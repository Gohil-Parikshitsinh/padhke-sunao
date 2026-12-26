"""Build the SAMPLE results cache shipped in data/kaggle_results_sample/ so the demo runs before the real
Kaggle results exist. It is produced WITHOUT Patram:

- the 40 synthetic test documents of data/testset/ (TL-2 generator, seed 7; images are NOT copied, the cache
  points at data/testset/images/);
- a scripted stand-in "model" (SampleBackend) answers from the ground truth "as printed", says "unclear" on every
  deliberately destroyed field, abstains on one mildly damaged amount, and gives a DIFFERENT second reading for
  one amount, so the demo shows every state: read, read twice, unclear, failed verification;
- those outputs go through the REAL pipeline (padhke_sunao.pipeline.run_document: parser, safety rules,
  verify-before-speaking, Gujarati/Hindi templates) with a fixed "today", so the cache is reproducible;
- metrics come from the real scorer (evaluation.score) on these outputs;
- audio clips are short placeholder TONES (not speech), only to exercise the audio player.

    python -m app.build_sample --out data/kaggle_results_sample
"""
from __future__ import annotations

import argparse
import datetime
import json
import math
import shutil
import struct
import wave
from pathlib import Path

from padhke_sunao.patram_client import PatramClient
from padhke_sunao.schema import FIELD_NAMES, DocResult

from app import batch

REPO = Path(__file__).resolve().parent.parent
GT_PATH = REPO / "data" / "testset" / "ground_truth.jsonl"
SAMPLE_TODAY = datetime.date(2027, 1, 24)   # puts a few test documents 1-3 days before their last date
MILD_ABSTAIN = {"ps_022": ("amount", "page is tilted; digits not certain")}
VERIFY_DISAGREE = {"ps_009": "amount"}      # second reading of the amount differs -> UNCLEAR (failed verification)
TONE_EXTRA = ("ps_009",)                    # always give these placeholder audio (used in screenshots/video)


def _reason(degradation: str, field: str) -> str:
    for part in (degradation or "").split("+"):
        kind, _, target = part.partition(":")
        if target == field or not target:
            return {"smudge": "smudged", "tear": "torn away", "localblur": "blurred"}.get(kind, "not legible")
    return "not legible"


def _as_printed(field: str, v: str) -> str:
    if field == "amount":
        return f"Rs. {v}"
    if field == "due_date":
        return "-".join(reversed(v.split("-")))
    return v


class SampleBackend:
    """Scripted stand-in for Patram: answers extraction and verification prompts from the ground truth."""

    def __init__(self, gts, root: Path):
        self.by_path = {str(root / g.image_path): g for g in gts}

    def generate(self, image_path: str, prompt: str) -> str:
        from padhke_sunao.verify import VERIFY_PROMPTS

        g = self.by_path[image_path]
        for field, vp in VERIFY_PROMPTS.items():
            if prompt == vp:
                v = g.values.get(field)
                if VERIFY_DISAGREE.get(g.doc_id) == field:
                    v = f"{float(v) * 10:.2f}" if field == "amount" else v  # a misplaced decimal point
                return _as_printed(field, v) if v else "UNCLEAR"
        out = {}
        for name in FIELD_NAMES:
            v = g.values.get(name)
            if name in g.unreadable:
                out[name] = {"value": None, "status": "unclear", "reason": _reason(g.degradation, name)}
            elif MILD_ABSTAIN.get(g.doc_id, (None,))[0] == name:
                out[name] = {"value": None, "status": "unclear", "reason": MILD_ABSTAIN[g.doc_id][1]}
            elif v is None:
                out[name] = {"value": None, "status": "absent", "reason": "not in this document"}
            else:
                out[name] = {"value": _as_printed(name, v), "status": "read", "reason": None}
        return json.dumps(out, ensure_ascii=False)


def _tone_wav(path: Path, freq: float, seconds: float = 1.0, rate: int = 16000) -> str:
    with wave.open(str(path), "w") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(rate)
        frames = b"".join(
            struct.pack("<h", int(6000 * math.sin(2 * math.pi * freq * i / rate) * min(1, (rate * seconds - i) / 800)))
            for i in range(int(rate * seconds))
        )
        w.writeframes(frames)
    return str(path)


def build(out_dir: str) -> dict:
    from padhke_sunao.pipeline import run_document

    out = Path(out_dir)
    if out.exists():
        shutil.rmtree(out)
    gts = batch.load_ground_truth(GT_PATH)
    client = PatramClient(SampleBackend(gts, REPO))
    stats = batch.run_batch(gts, client, out, run_fn=run_document, repo_root=REPO, langs=("gu", "hi", "en"),
                            today=SAMPLE_TODAY)
    batch.finalize(gts, out, repo_root=REPO, copy_images=False)

    results = {d["doc_id"]: DocResult.from_dict(d) for d in batch.read_jsonl(out / batch.RESULTS)}
    demo = batch.pick_demo_subset(gts, results)
    freqs = {"gu": 440.0, "hi": 660.0}
    batch.synthesize_demo(list(dict.fromkeys(demo + list(TONE_EXTRA))), out,
                          lambda text, lang, p: _tone_wav(Path(p), freqs[lang]))

    from evaluation.score import score, write_report

    res = score(results, gts)
    write_report(res, out, title="SAMPLE evaluation (scripted stand-in model, NOT Patram)")
    metrics = json.loads((out / "metrics.json").read_text(encoding="utf-8"))
    metrics["SAMPLE"] = True
    (out / "metrics.json").write_text(json.dumps(metrics, indent=2, ensure_ascii=False), encoding="utf-8")
    (out / "README.md").write_text(
        "# SAMPLE results cache (not real)\n\nBuilt by `python -m app.build_sample`: the 40 synthetic test documents "
        "read by a scripted stand-in model (no Patram) through the real pipeline. Audio files are placeholder tones, "
        "not speech. Replace with the real Kaggle results in data/kaggle_results/.\n", encoding="utf-8")
    batch.write_run_info(out, {"sample": True, "model": "SampleBackend (scripted, no Patram) + real pipeline",
                               "today": str(SAMPLE_TODAY), "demo_subset": demo,
                               "batch": {k: v for k, v in stats.items() if k != "seconds"}})
    return metrics.get("overall", metrics)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--out", default="data/kaggle_results_sample")
    args = ap.parse_args(argv)
    print(build(args.out))


if __name__ == "__main__":
    main()
