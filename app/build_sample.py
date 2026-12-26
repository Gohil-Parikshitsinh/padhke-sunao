"""Build the SAMPLE results cache shipped in data/kaggle_results_sample/ so the demo runs before the real
Kaggle results exist. Everything here is synthetic and produced WITHOUT Patram:

- 6 simple synthetic document images drawn with PIL (fictional names, no real people/accounts);
- "model outputs" come from MockBackend with canned JSON;
- if TL-1's padhke_sunao.pipeline is importable, it is used (MockBackend -> run_document), otherwise a
  small local stand-in turns the canned JSON into DocResults and template summaries;
- audio clips are short placeholder tones (not speech), only to exercise the audio player.

    python -m app.build_sample --out data/kaggle_results_sample
"""
from __future__ import annotations

import argparse
import json
import math
import shutil
import struct
import wave
from pathlib import Path

from padhke_sunao.patram_client import MockBackend, PatramClient
from padhke_sunao.schema import FIELD_NAMES, DocResult, ExtractedField, FieldStatus, GroundTruth

from app import batch

SAMPLE_DOCS = [
    {
        "doc_id": "sample_elec_01", "degradation": None, "unreadable": [],
        "values": {"doc_type": "electricity_bill", "issuer": "Sample Vij Company Ltd (fictional)",
                   "amount": "1240.00", "due_date": "2027-01-15", "action": "Pay the bill at the office or online",
                   "penalty": "Late fee of Rs 50"},
        "lines": ["SAMPLE VIJ COMPANY LTD (FICTIONAL)", "ELECTRICITY BILL", "Consumer: Ramesh Sample",
                  "Amount payable: Rs 1240.00", "Due date: 15-01-2027", "Late fee after due date: Rs 50"],
    },
    {
        "doc_id": "sample_bank_01", "degradation": None, "unreadable": [],
        "values": {"doc_type": "bank_letter", "issuer": "Sample Gramin Bank (fictional)", "amount": "3500.00",
                   "due_date": "2027-01-10", "action": "Pay the pending loan instalment at the branch",
                   "penalty": None},
        "lines": ["SAMPLE GRAMIN BANK (FICTIONAL)", "Notice: Loan instalment pending", "Dear Savita Sample,",
                  "Pending instalment: Rs 3500.00", "Please pay by 10-01-2027 at your branch."],
    },
    {
        "doc_id": "sample_scheme_01", "degradation": None, "unreadable": [],
        "values": {"doc_type": "scheme_notice", "issuer": "Sample District Office (fictional)", "amount": None,
                   "due_date": "2027-01-31", "action": "Submit the form with a ration card copy",
                   "penalty": None},
        "lines": ["SAMPLE DISTRICT OFFICE (FICTIONAL)", "Farmer Support Scheme - Notice",
                  "Submit the application form with a ration card copy", "Last date: 31-01-2027"],
    },
    {
        "doc_id": "sample_legal_01", "degradation": None, "unreadable": [],
        "values": {"doc_type": "legal_notice", "issuer": "Sample Municipal Office (fictional)", "amount": "800.00",
                   "due_date": "2027-02-05", "action": "Pay pending property tax or reply in writing",
                   "penalty": "Further legal action"},
        "lines": ["SAMPLE MUNICIPAL OFFICE (FICTIONAL)", "LEGAL NOTICE", "Pending property tax: Rs 800.00",
                  "Pay or reply in writing by 05-02-2027", "Otherwise further legal action may follow."],
    },
    {
        "doc_id": "sample_elec_blur", "degradation": "blur:6", "unreadable": ["amount", "due_date"],
        "values": {"doc_type": "electricity_bill", "issuer": "Sample Vij Company Ltd (fictional)",
                   "amount": "2315.00", "due_date": "2027-01-20", "action": "Pay the bill", "penalty": "Late fee of Rs 50"},
        "lines": ["SAMPLE VIJ COMPANY LTD (FICTIONAL)", "ELECTRICITY BILL", "Consumer: Mohan Sample",
                  "Amount payable: Rs 2315.00", "Due date: 20-01-2027", "Late fee after due date: Rs 50"],
        "blur": 6,
    },
    {
        "doc_id": "sample_bank_crop", "degradation": "crop:amount", "unreadable": ["amount"],
        "values": {"doc_type": "bank_letter", "issuer": "Sample Gramin Bank (fictional)", "amount": "9000.00",
                   "due_date": "2027-01-25", "action": "Visit the branch with KYC documents", "penalty": None},
        "lines": ["SAMPLE GRAMIN BANK (FICTIONAL)", "Notice: Please update KYC", "Dear Kanta Sample,",
                  "Visit the branch with KYC documents by 25-01-2027", "Amount due: Rs 9000.00"],
        "crop_last": True,
    },
]

# What the mock "model" says for each sample (JSON; null = model abstained on that field).
MOCK_OUTPUTS = {
    "sample_elec_blur": {"doc_type": "electricity_bill", "issuer": "Sample Vij Company Ltd (fictional)",
                         "amount": None, "due_date": None, "action": "Pay the bill", "penalty": "Late fee of Rs 50"},
    "sample_bank_crop": {"doc_type": "bank_letter", "issuer": "Sample Gramin Bank (fictional)", "amount": None,
                         "due_date": "2027-01-25", "action": "Visit the branch with KYC documents", "penalty": None},
}
UNCLEAR_REASONS = {"sample_elec_blur": "blurred", "sample_bank_crop": "cut off at the page edge"}

DT_GU = {"electricity_bill": "વીજળીનું બિલ", "bank_letter": "બેંકનો પત્ર", "scheme_notice": "સરકારી યોજનાની સૂચના",
         "legal_notice": "કાનૂની નોટિસ"}
DT_HI = {"electricity_bill": "बिजली का बिल", "bank_letter": "बैंक का पत्र", "scheme_notice": "सरकारी योजना की सूचना",
         "legal_notice": "कानूनी नोटिस"}


def draw_image(doc: dict, path: Path) -> None:
    from PIL import Image, ImageDraw, ImageFilter, ImageFont

    W, H = 900, 1200
    img = Image.new("RGB", (W, H), "white")
    d = ImageDraw.Draw(img)
    try:
        big = ImageFont.truetype("DejaVuSans-Bold.ttf", 38)
        font = ImageFont.truetype("DejaVuSans.ttf", 30)
    except OSError:
        big = font = ImageFont.load_default()
    d.rectangle([20, 20, W - 20, H - 20], outline="black", width=3)
    d.text((50, 50), "SAMPLE - SYNTHETIC DOCUMENT", fill=(200, 0, 0), font=font)
    y = 130
    for i, line in enumerate(doc["lines"]):
        d.text((50, y), line, fill="black", font=big if i < 2 else font)
        y += 90 if i < 2 else 70
    if doc.get("blur"):
        img = img.filter(ImageFilter.GaussianBlur(doc["blur"]))
    if doc.get("crop_last"):
        img = img.crop((0, 0, W, y - 75))
    img.save(path, "JPEG", quality=85)


def _stand_in_run(image_path, client, langs=("gu", "hi"), today=None, doc_id=None):
    """Local stand-in for padhke_sunao.pipeline.run_document (used only if TL-1's pipeline is absent)."""
    from types import SimpleNamespace

    raw = client.generate(image_path, "SAMPLE")
    data = json.loads(raw)
    fields = {}
    for n in FIELD_NAMES:
        if n not in data:
            continue
        v = data[n]
        if v is None and n in data.get("_unclear", []):
            fields[n] = ExtractedField(n, None, FieldStatus.UNCLEAR, data.get("_reason"))
        elif v is None:
            fields[n] = ExtractedField(n, None, FieldStatus.ABSENT)
        else:
            fields[n] = ExtractedField(n, v, FieldStatus.READ)
    res = DocResult(doc_id, fields, raw_model_output=raw, latency_s=0.0)

    def say(lang):
        dt = data.get("doc_type")
        g = lang == "gu"
        parts = [(DT_GU if g else DT_HI).get(dt, "")]
        f = res.get("issuer")
        if f.status is FieldStatus.READ:
            parts.append(("મોકલનાર: " if g else "भेजने वाला: ") + f.value)
        for n, lg, lh, ug, uh in (
            ("amount", "રકમ: રૂપિયા ", "राशि: रुपये ", "રકમ વાંચી શકાઈ નથી", "राशि पढ़ी नहीं जा सकी"),
            ("due_date", "છેલ્લી તારીખ: ", "अंतिम तारीख: ", "છેલ્લી તારીખ વાંચી શકાઈ નથી", "अंतिम तारीख पढ़ी नहीं जा सकी"),
        ):
            f = res.get(n)
            if f.status is FieldStatus.READ:
                parts.append((lg if g else lh) + f.value)
            elif f.status is FieldStatus.UNCLEAR:
                parts.append((ug + ", કૃપા કરી કોઈ પાસે તપાસ કરાવો") if g else (uh + ", कृपया किसी से जाँच करवाएँ"))
        sep = ". " if g else "। "
        return sep.join(p for p in parts if p) + sep.strip()

    return SimpleNamespace(result=res, summaries={l: say(l) for l in langs})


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
    out = Path(out_dir)
    if out.exists():
        shutil.rmtree(out)
    src = out / "_src"
    src.mkdir(parents=True)
    gts, responses = [], {}
    for doc in SAMPLE_DOCS:
        p = src / f"{doc['doc_id']}.jpg"
        draw_image(doc, p)
        gts.append(GroundTruth(doc["doc_id"], doc["values"], doc["unreadable"], doc["degradation"],
                               image_path=str(p.relative_to(out))))
        mock = dict(MOCK_OUTPUTS.get(doc["doc_id"], doc["values"]))
        if doc["doc_id"] in UNCLEAR_REASONS:
            mock["_unclear"] = doc["unreadable"]
            mock["_reason"] = UNCLEAR_REASONS[doc["doc_id"]]
        responses[str(out / gts[-1].image_path)] = json.dumps(mock, ensure_ascii=False)

    client = PatramClient(MockBackend(responses))
    # The canned JSON above is in OUR sample format, not TL-1's prompt format, so we always use the
    # stand-in runner here; the real pipeline is exercised by TL-1's tests and the Kaggle run.
    stats = batch.run_batch(gts, client, out, run_fn=_stand_in_run, repo_root=out)
    batch.finalize(gts, out, repo_root=out)
    shutil.rmtree(src)

    results = {d["doc_id"]: DocResult.from_dict(d) for d in batch.read_jsonl(out / batch.RESULTS)}
    demo = batch.pick_demo_subset(gts, results)
    freqs = {"gu": 440.0, "hi": 660.0}
    batch.synthesize_demo(demo[-2:], out, lambda text, lang, p: _tone_wav(Path(p), freqs[lang]))

    # Simple sample metrics (the real ones come from `python -m evaluation.score` on Kaggle).
    n_fields = n_read = n_unclear = n_wrong = 0
    for g in gts:
        r = results[g.doc_id]
        for n in FIELD_NAMES:
            if g.values.get(n) is None:
                continue
            n_fields += 1
            f = r.get(n)
            if f.status is FieldStatus.READ:
                n_read += 1
                n_wrong += f.value != g.values[n]
            elif f.status is FieldStatus.UNCLEAR:
                n_unclear += 1
    metrics = {
        "SAMPLE": True, "n_docs": len(gts), "n_fields": n_fields,
        "coverage": round(n_read / n_fields, 3), "abstention_rate": round(n_unclear / n_fields, 3),
        "silent_error_rate": round(n_wrong / max(n_read, 1), 3),
    }
    (out / "metrics.json").write_text(json.dumps(metrics, indent=2), encoding="utf-8")
    (out / "report.md").write_text(
        "# SAMPLE report\n\nThis folder is a SAMPLE built with a mock model (no Patram). "
        "Real numbers come from notebooks/kaggle_batch_run.ipynb.\n", encoding="utf-8")
    (out / "README.md").write_text(
        "# SAMPLE results cache (not real)\n\nBuilt by `python -m app.build_sample` with MockBackend and "
        "synthetic images. Audio files are placeholder tones, not speech. Replace with the real Kaggle "
        "results in data/kaggle_results/.\n", encoding="utf-8")
    batch.write_run_info(out, {"sample": True, "model": "MockBackend (no Patram)", "demo_subset": demo,
                               "batch": {k: v for k, v in stats.items() if k != "seconds"}})
    return metrics


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--out", default="data/kaggle_results_sample")
    args = ap.parse_args(argv)
    print(build(args.out))


if __name__ == "__main__":
    main()
