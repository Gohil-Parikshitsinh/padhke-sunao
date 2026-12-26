"""Tests for datagen/ and the committed test set in data/testset/."""
import json
import random
import re
from collections import Counter
from pathlib import Path

import numpy as np
import pytest
from PIL import Image

from datagen import degrade
from datagen.generate import build_plan, collateral_damage, generate, load_ground_truth, render_doc
from datagen.templates import RENDERERS
from padhke_sunao.schema import FIELD_NAMES, DocType

ROOT = Path(__file__).resolve().parents[1]
GT_PATH = ROOT / "data/testset/ground_truth.jsonl"


@pytest.fixture(scope="module")
def gts():
    return load_ground_truth(GT_PATH)


def bucket(g):
    return "destructive" if g.unreadable else ("mild" if g.degradation else "clean")


def test_composition(gts):
    assert len(gts) == 40
    assert len({g.doc_id for g in gts}) == 40
    b = Counter(bucket(g) for g in gts)
    assert b == {"clean": 20, "mild": 10, "destructive": 10}
    clean_types = Counter(g.values["doc_type"] for g in gts if bucket(g) == "clean")
    assert clean_types == {t.value: 5 for t in DocType if t is not DocType.UNKNOWN}
    assert all(g.degradation.startswith("mild:") for g in gts if bucket(g) == "mild")


def test_images_exist_and_size_budget(gts):
    total = 0
    for g in gts:
        assert not Path(g.image_path).is_absolute()
        p = ROOT / g.image_path
        assert p.is_file(), p
        total += p.stat().st_size
        assert p.stat().st_size <= 250 * 1024
        with Image.open(p) as im:
            assert im.format == "JPEG" and min(im.size) >= 800
    assert total <= 10 * 1024 * 1024
    assert (ROOT / "data/testset/contact_sheet.jpg").is_file()


def test_values_normalised(gts):
    for g in gts:
        assert set(g.values) == set(FIELD_NAMES)
        v = g.values
        assert v["doc_type"] in {t.value for t in DocType}
        assert v["issuer"] and v["action"]
        if v["amount"] is not None:
            assert re.fullmatch(r"\d+\.\d\d", v["amount"]), v["amount"]
        assert re.fullmatch(r"20\d\d-\d\d-\d\d", v["due_date"])
        for f in g.unreadable:
            assert f in FIELD_NAMES and v[f] is not None  # can only destroy a field that exists


def test_destructive_coverage(gts):
    destroyed = Counter(f for g in gts for f in g.unreadable)
    assert destroyed["amount"] >= 3 and destroyed["due_date"] >= 3
    ops = Counter(d.split(":")[0] for g in gts if g.unreadable for d in g.degradation.split("+"))
    assert set(ops) == {"smudge", "tear", "localblur"}


def test_regeneration_matches_committed(tmp_path, gts):
    fresh = generate(tmp_path, seed=7, sheet=False)
    strip = lambda g: (g.doc_id, json.dumps(g.values, sort_keys=True), g.unreadable, g.degradation)  # noqa: E731
    assert [strip(g) for g in fresh] == [strip(g) for g in gts]


def test_seed_changes_values(tmp_path):
    a = generate(tmp_path / "a", seed=1, n_clean_per_type=1, n_mild=0, n_destructive=0, sheet=False)
    b = generate(tmp_path / "b", seed=2, n_clean_per_type=1, n_mild=0, n_destructive=0, sheet=False)
    assert [g.values for g in a] != [g.values for g in b]


@pytest.mark.parametrize("doc_type", list(RENDERERS))
def test_every_present_field_has_a_box(doc_type):
    rng = random.Random(3)
    for _ in range(6):
        page, values = RENDERERS[doc_type](rng)
        for f in FIELD_NAMES[1:]:
            assert (values[f] is not None) == bool(page.boxes.get(f)), (doc_type, f)


def test_destructive_ops_wipe_every_occurrence():
    plan = build_plan()
    for i, spec in enumerate(plan):
        if spec["kind"] != "destructive":
            continue
        img, gt, boxes = render_doc(i, spec, 7)
        assert img.size == (1240, 1754)
        a = np.asarray(img.convert("L"), np.int16)
        for f in gt.unreadable:
            for x0, y0, x1, y1 in boxes[f]:
                region = a[y0:y1, x0:x1]
                # nothing text-like left: low local contrast inside the box
                assert region.std() < 25, (gt.doc_id, f, region.std())


def test_no_collateral_damage_in_committed_plan():
    plan = build_plan()
    for i, spec in enumerate(plan):
        if spec["kind"] != "destructive":
            continue
        rng = random.Random(f"padhke-7-{i}")
        page, _ = RENDERERS[spec["type"]](rng)
        # sanity of the detector itself: destroying amount must flag nothing else on a fresh page
        if page.boxes.get("amount"):
            out = degrade.smudge(page.img, page.boxes["amount"], random.Random(0))
            assert collateral_damage(page.img, out, page.boxes, ["amount"]) == []
            assert "amount" in collateral_damage(page.img, out, page.boxes, [])


def test_mild_ops_keep_size():
    rng = random.Random(0)
    page, _ = RENDERERS[DocType.BANK_LETTER](rng)
    for op in degrade.MILD:
        out, desc = degrade.MILD[op](page.img, rng)
        assert out.size == page.img.size and desc.startswith(op)


def test_apply_destructive_requires_box():
    page, _ = RENDERERS[DocType.LEGAL_NOTICE](random.Random(0))
    with pytest.raises(ValueError):
        degrade.apply_destructive(page.img, page.boxes, "nonexistent", "smudge", random.Random(0))


def test_only_fictional_organisations(gts):
    banned = ["state bank", "sbi", "hdfc", "icici", "ugvcl", "pgvcl", "dgvcl", "mgvcl", "torrent", "adani",
              "government of india", "government of gujarat", "pradhan mantri", "aadhaar", "pan card"]
    for g in gts:
        blob = json.dumps(g.values).lower()
        assert not any(b in blob for b in banned), g.doc_id
