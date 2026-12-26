"""Build the deterministic synthetic test set.

    python -m datagen.generate --out data/testset --seed 7

Writes <out>/images/*.jpg, <out>/ground_truth.jsonl (one GroundTruth per line)
and <out>/contact_sheet.jpg. Composition (default): 20 clean (5 per type),
10 mildly degraded, 10 destructively degraded. Same seed -> identical output.
"""
from __future__ import annotations

import argparse
import json
import os
import random
from dataclasses import asdict
from pathlib import Path

from PIL import Image, ImageDraw

from padhke_sunao.schema import DocType, GroundTruth

from . import degrade
from .canvas import font
from .templates import NOTES, RENDERERS

REPO_ROOT = Path(__file__).resolve().parents[1]
TYPES = [DocType.ELECTRICITY_BILL, DocType.BANK_LETTER, DocType.SCHEME_NOTICE, DocType.LEGAL_NOTICE]

MILD_PLAN = [["blur", "jpeg"], ["rotate"], ["lowlight"], ["perspective"], ["perspective", "lowlight"],
             ["rotate", "blur"], ["jpeg"], ["perspective", "jpeg"], ["lowlight", "blur"], ["rotate", "jpeg"]]
# each entry: list of (op, field) destroyed on that document
DESTRUCTIVE_PLAN = [[("smudge", "amount")], [("tear", "due_date")], [("localblur", "amount")],
                    [("smudge", "amount")], [("tear", "due_date")], [("localblur", "due_date")],
                    [("localblur", "penalty")], [("smudge", "issuer")],
                    [("tear", "due_date"), ("smudge", "amount")], [("localblur", "action")]]
NOTE_SLOTS = {3, 12}  # clean docs that carry a handwritten note


def build_plan(n_clean_per_type=5, n_mild=10, n_destructive=10):
    plan = []
    for k in range(n_clean_per_type):
        for t in TYPES:
            plan.append({"type": t, "kind": "clean"})
    for k in range(n_mild):
        plan.append({"type": TYPES[k % 4], "kind": "mild", "ops": MILD_PLAN[k % len(MILD_PLAN)]})
    for k in range(n_destructive):
        plan.append({"type": TYPES[(k + 2) % 4], "kind": "destructive",
                     "ops": DESTRUCTIVE_PLAN[k % len(DESTRUCTIVE_PLAN)]})
    return plan


def _rel(path: Path) -> str:
    path = path.resolve()
    try:
        return path.relative_to(REPO_ROOT).as_posix()
    except ValueError:
        return str(path)


def render_doc(i: int, spec: dict, seed: int):
    """Returns (PIL image, GroundTruth without image_path)."""
    rng = random.Random(f"padhke-{seed}-{i}")
    renderer = RENDERERS[spec["type"]]
    note = rng.choice(NOTES) if (spec["kind"] == "clean" and i in NOTE_SLOTS) else None
    need = [f for _, f in spec.get("ops", [])] if spec["kind"] == "destructive" else []
    for _ in range(50):  # re-draw until the doc has every field we must destroy
        page, values = renderer(rng, note=note)
        if all(values.get(f) is not None and page.boxes.get(f) for f in need):
            break
    else:  # pragma: no cover
        raise RuntimeError(f"could not render doc {i} with fields {need}")
    doc_id = f"ps_{i + 1:03d}"
    img, unreadable, deg = page.img, [], None
    if spec["kind"] == "mild":
        img, deg = degrade.apply_mild(img, rng, spec["ops"])
    elif spec["kind"] == "destructive":
        clean = img
        for _attempt in range(20):
            img, descs = clean, []
            for op, fld in spec["ops"]:
                img, d = degrade.apply_destructive(img, page.boxes, fld, op, rng)
                descs.append(d)
            if not collateral_damage(clean, img, page.boxes, need):
                break
        else:  # pragma: no cover
            raise RuntimeError(f"doc {i}: destruction keeps damaging other fields")
        unreadable = list(need)
        deg = "+".join(descs)
    gt = GroundTruth(doc_id=doc_id, values=values, unreadable=unreadable, degradation=deg)
    return img, gt, page.boxes


def collateral_damage(before, after, boxes, targets, tol=0.02) -> list[str]:
    """Fields (other than targets) whose EVERY occurrence had > tol of its pixels altered.
    A field stays readable if at least one copy is untouched."""
    import numpy as np
    diff = np.abs(np.asarray(before, np.int16) - np.asarray(after, np.int16)).max(axis=2) > 25
    hurt = []
    for fld, bxs in boxes.items():
        if fld in targets:
            continue
        if all(diff[y0:y1, x0:x1].mean() > tol for x0, y0, x1, y1 in bxs):
            hurt.append(fld)
    return hurt


def contact_sheet(items, path, cols=8, tw=190):
    th = int(tw * 1754 / 1240)
    rows = (len(items) + cols - 1) // cols
    sheet = Image.new("RGB", (cols * (tw + 10) + 10, rows * (th + 34) + 10), (235, 235, 235))
    d = ImageDraw.Draw(sheet)
    for k, (img, gt) in enumerate(items):
        r, c = divmod(k, cols)
        x, y = 10 + c * (tw + 10), 10 + r * (th + 34)
        sheet.paste(img.resize((tw, th), Image.LANCZOS), (x, y))
        label = f"{gt.doc_id} {gt.values['doc_type'][:5]} {'clean' if not gt.degradation else gt.degradation[:16]}"
        d.text((x, y + th + 6), label, fill=(20, 20, 20), font=font("cond", 13))
    sheet.save(path, "JPEG", quality=80, optimize=True)


def generate(out: str | os.PathLike, seed: int = 7, n_clean_per_type=5, n_mild=10, n_destructive=10,
             sheet: bool = True) -> list[GroundTruth]:
    out = Path(out)
    (out / "images").mkdir(parents=True, exist_ok=True)
    gts, thumbs = [], []
    for i, spec in enumerate(build_plan(n_clean_per_type, n_mild, n_destructive)):
        img, gt, _ = render_doc(i, spec, seed)
        p = out / "images" / f"{gt.doc_id}.jpg"
        degrade.save_jpeg(img, p)
        gt.image_path = _rel(p)
        gts.append(gt)
        if sheet:
            thumbs.append((img, gt))
    with open(out / "ground_truth.jsonl", "w", encoding="utf-8") as f:
        for gt in gts:
            f.write(json.dumps(asdict(gt), ensure_ascii=False, sort_keys=True) + "\n")
    if sheet:
        contact_sheet(thumbs, out / "contact_sheet.jpg")
    return gts


def load_ground_truth(path) -> list[GroundTruth]:
    with open(path, encoding="utf-8") as f:
        return [GroundTruth(**json.loads(line)) for line in f if line.strip()]


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--out", default="data/testset")
    ap.add_argument("--seed", type=int, default=7)
    ap.add_argument("--clean-per-type", type=int, default=5)
    ap.add_argument("--mild", type=int, default=10)
    ap.add_argument("--destructive", type=int, default=10)
    ap.add_argument("--no-sheet", action="store_true")
    a = ap.parse_args(argv)
    gts = generate(a.out, a.seed, a.clean_per_type, a.mild, a.destructive, sheet=not a.no_sheet)
    n_d = sum(1 for g in gts if g.unreadable)
    n_m = sum(1 for g in gts if g.degradation and not g.unreadable)
    print(f"wrote {len(gts)} docs to {a.out}: {len(gts) - n_d - n_m} clean, {n_m} mild, {n_d} destructive")


if __name__ == "__main__":
    main()
