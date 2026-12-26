"""Demo app loads the shipped SAMPLE cache; batch helpers; static export. No GPU, no network."""
import json
import types
from pathlib import Path

import pytest

from app import batch
from app.cache import load_cache
import _tl1_stubs
from app.render import metrics_html, sample_banner
from padhke_sunao.patram_client import MockBackend, PatramClient
from padhke_sunao.schema import DocResult, ExtractedField, FieldStatus, GroundTruth

_tl1_stubs.install()  # TEMPORARY until TL-1's urgency/qa are on main
REPO = Path(__file__).resolve().parent.parent
SAMPLE = REPO / "data" / "kaggle_results_sample"


def test_sample_cache_loads_and_is_labelled_sample():
    cache = load_cache(SAMPLE)
    assert cache.is_sample and cache.run_info["today"] == "2027-01-24"
    assert len(cache.docs) == 40
    assert "SAMPLE" in sample_banner(cache)
    for d in cache.docs:
        assert d.image and Path(d.image).exists()  # images resolved from data/testset/, not copied
        assert d.summaries.get("gu") and d.summaries.get("hi") and d.summaries.get("en")
    d = cache.by_id("ps_009")
    assert d.result.get("amount").status is FieldStatus.UNCLEAR and d.audio.get("gu")
    assert "silent_error_rate" in metrics_html(cache)


def test_missing_cache_has_helpful_error(tmp_path):
    with pytest.raises(FileNotFoundError, match="kaggle_results_sample"):
        load_cache(tmp_path)


def test_build_ui_with_sample_cache():
    gr = pytest.importorskip("gradio")
    from app.demo import build_ui

    ui = build_ui(load_cache(SAMPLE))
    assert isinstance(ui, gr.Blocks)


def test_demo_main_falls_back_to_sample(monkeypatch, tmp_path):
    pytest.importorskip("gradio")
    import app.demo as demo

    launched = {}

    class FakeUI:
        def launch(self, **kw):
            launched.update(kw)

    monkeypatch.setattr(demo, "build_ui",
                        lambda cache, live=None, today=None: (launched.update(n=len(cache.docs), today=today), FakeUI())[1])
    demo.main(["--results", str(tmp_path / "nope"), "--mcp"])
    assert launched["n"] == 40 and launched["server_port"] == 7860 and launched["mcp_server"] is True
    assert str(launched["today"]) == "2027-01-24"  # from the cache's run_info.json, not the wall clock


def test_static_export_produces_self_contained_html(tmp_path):
    from app.static_demo import export

    out = export(str(SAMPLE), str(tmp_path / "demo.html"), only=["ps_009", "ps_001"])
    page = Path(out).read_text(encoding="utf-8")
    assert page.startswith("<!doctype html>")
    assert page.count('data-view="result"') == 2 and page.count('data-view="show"') == 2
    assert "data:image/jpeg;base64," in page and "data:audio/" in page and "<audio" in page
    assert "SAMPLE DATA" in page and "Unclear" in page and "Please check this for me" in page
    assert 'src="/' not in page and 'src="data/' not in page  # nothing external
    assert "512.00" not in page and "₹512" not in page and "5120" not in page  # ps_009's unclear amount
    full = Path(export(str(SAMPLE), str(tmp_path / "all.html"), lang="hi", embed_audio=False))
    assert full.read_text().count('data-view="result"') == 40 and "data:audio/" not in full.read_text()


# --------------------------------------------------------------------------- batch helpers
def _gts(tmp_path, n=4):
    from PIL import Image

    gts = []
    for i in range(n):
        p = tmp_path / f"d{i}.jpg"
        Image.new("RGB", (10, 10)).save(p)
        gts.append(GroundTruth(f"d{i}", {"doc_type": "bank_letter"}, ["amount"] if i == 3 else [],
                               "blur:6" if i == 3 else None, p.name))
    return gts


def _run(image_path, client, langs=("gu", "hi"), today=None, doc_id=None):
    client.generate(image_path, "p")
    r = DocResult(doc_id, {"amount": ExtractedField("amount", "1.00", FieldStatus.READ)})
    return types.SimpleNamespace(result=r, summaries={l: l + doc_id for l in langs})


def test_run_batch_is_resume_safe_and_survives_errors(tmp_path):
    gts = _gts(tmp_path)
    out = tmp_path / "out"
    client = PatramClient(MockBackend())
    calls = {"n": 0}

    def flaky(image_path, client, **kw):
        calls["n"] += 1
        if kw["doc_id"] == "d2":
            raise RuntimeError("boom")
        return _run(image_path, client, **kw)

    s1 = batch.run_batch(gts, client, out, run_fn=flaky, repo_root=tmp_path)
    assert s1["ran"] == 3 and set(s1["errors"]) == {"d2"}
    # simulate a crash mid-write: a half line at the end must be ignored
    with open(out / batch.RESULTS, "a") as f:
        f.write('{"doc_id": "d2", "fie')
    s2 = batch.run_batch(gts, client, out, run_fn=_run, repo_root=tmp_path)
    assert s2["ran"] == 1 and s2["skipped"] == 3
    assert batch.done_ids(out) == {"d0", "d1", "d2", "d3"}


def test_finalize_fills_missing_with_abstain_and_copies_images(tmp_path):
    gts = _gts(tmp_path)
    out = tmp_path / "out"
    batch.run_batch(gts[:2], PatramClient(MockBackend()), out, run_fn=_run, repo_root=tmp_path)
    fin = batch.finalize(gts, out, repo_root=tmp_path)
    assert fin["filled_with_abstain"] == ["d2", "d3"]
    rows = {r["doc_id"]: DocResult.from_dict(r) for r in batch.read_jsonl(out / batch.RESULTS)}
    assert all(f.status is FieldStatus.UNCLEAR and f.value is None for f in rows["d3"].fields.values())
    assert json.loads((out / batch.SUMMARIES).read_text())["d0"]["gu"] == "gud0"
    assert (out / "images" / "d3.jpg").exists()
    cache = load_cache(out)
    assert len(cache.docs) == 4 and not cache.is_sample


def test_pick_demo_subset_one_per_type_plus_destroyed():
    gts = [GroundTruth(f"c{t}", {"doc_type": t}) for t in
           ("electricity_bill", "bank_letter", "scheme_notice", "legal_notice")]
    gts += [GroundTruth(f"x{i}", {"doc_type": "bank_letter"}, ["amount"], "blur:8") for i in range(3)]
    ids = batch.pick_demo_subset(gts)
    assert ids[:4] == ["celectricity_bill", "cbank_letter", "cscheme_notice", "clegal_notice"]
    assert len(ids) == 6 and all(i.startswith("x") for i in ids[4:])


def test_synthesize_demo_never_raises(tmp_path):
    (tmp_path / batch.SUMMARIES).write_text(json.dumps({"a": {"gu": "x", "hi": "y"}}))

    def synth(text, lang, path):
        if lang == "hi":
            raise RuntimeError("tts down")
        Path(path).write_bytes(b"RIFF")
        return path

    r = batch.synthesize_demo(["a", "missing"], tmp_path, synth, log=lambda m: None)
    assert r["made"] == ["a_gu.wav"] and len(r["skipped"]) == 3
    assert batch.synthesize_demo(["a"], tmp_path, None)["made"] == []


def test_slices_table_for_tl2_metrics(tmp_path):
    import shutil

    from app.render import slices_html

    d = tmp_path / "res"
    shutil.copytree(SAMPLE, d)
    (d / "metrics.json").write_text(json.dumps({
        "overall": {"coverage": 0.8, "silent_error_rate": 0.01},
        "by_degradation": {"mild": {"coverage": 0.7, "silent_error_rate": 0.0, "n_silent_errors": 0},
                           "clean": {"coverage": 0.9, "silent_error_rate": 0.02, "n_silent_errors": 1}},
    }))
    (d / "run_info.json").write_text(json.dumps({"sample": False}))
    cache = load_cache(d)
    html = slices_html(cache)
    assert html.index("clean") < html.index("mild") and "90.0%" in html and "Silent errors" in html
    assert "overall.coverage" in metrics_html(cache)
    assert "destructive" in slices_html(load_cache(SAMPLE))
