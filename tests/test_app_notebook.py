"""The Kaggle notebook is valid, contains every step, and actually runs end-to-end on stubs (no GPU, no network)."""
import json
import subprocess
import sys
import textwrap
import types
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parent.parent
NB = REPO / "notebooks" / "kaggle_batch_run.ipynb"
sys.path.insert(0, str(REPO / "notebooks"))
import build_notebook  # noqa: E402


def _nb():
    return json.loads(NB.read_text(encoding="utf-8"))


def test_notebook_is_valid_nbformat():
    nb = _nb()
    assert nb["nbformat"] == 4 and isinstance(nb["cells"], list)
    for c in nb["cells"]:
        assert c["cell_type"] in ("markdown", "code")
        assert isinstance(c["source"], list)
        if c["cell_type"] == "code":
            assert c["outputs"] == [] and c["execution_count"] is None
    try:
        import nbformat
    except ImportError:
        return
    nbformat.validate(nbformat.reads(NB.read_text(encoding="utf-8"), as_version=4))


def test_notebook_is_up_to_date_with_builder():
    built = build_notebook.build()
    for i, c in enumerate(built["cells"]):
        c["id"] = f"cell-{i:02d}"
    assert built == _nb(), "notebook is stale: run `python notebooks/build_notebook.py`"


def test_notebook_contains_every_required_step():
    nb = _nb()
    code = "\n".join("".join(c["source"]) for c in nb["cells"] if c["cell_type"] == "code")
    md = "\n".join("".join(c["source"]) for c in nb["cells"] if c["cell_type"] == "markdown")
    for marker in build_notebook.STEPS.values():
        assert marker in code, marker
    # first cell = instructions
    assert nb["cells"][0]["cell_type"] == "markdown"
    for s in ("GPU T4 x2", "Internet", "Run all"):
        assert s in md
    for s in ("REPO_URL", "https://github.com/Gohil-Parikshitsinh/padhke-sunao", "HFBackend(", "LOAD_IN_4BIT",
              "run_document", "evaluation.score", "torch.cuda.empty_cache", "synthesize", "padhke_results.zip",
              "tqdm", "resume", "datagen.generate"):
        assert s.lower() in (code + md).lower(), s
    # install cell mirrors requirements-gpu.txt
    for line in (REPO / "requirements-gpu.txt").read_text().splitlines():
        line = line.split("#")[0].strip()
        if line:
            assert f'"{line}"' in code


# --------------------------------------------------------------------------- end-to-end dry run on stubs
FAKE_SCORE = textwrap.dedent('''
    import argparse, json, os
    ap = argparse.ArgumentParser(); ap.add_argument("--results"); ap.add_argument("--gt"); ap.add_argument("--out")
    a = ap.parse_args()
    n = sum(1 for l in open(a.results) if l.strip())
    os.makedirs(a.out, exist_ok=True)
    json.dump({"n_docs": n}, open(os.path.join(a.out, "metrics.json"), "w"))
    open(os.path.join(a.out, "report.md"), "w").write("# fake report")
    open(os.path.join(a.out, "per_field.csv"), "w").write("field,acc\\n")
''')


def _make_gt(clone: Path):
    from PIL import Image

    d = clone / "data" / "testset"
    (d / "images").mkdir(parents=True)
    rows = []
    types_ = ["electricity_bill", "bank_letter", "scheme_notice", "legal_notice"]
    for i in range(8):
        doc_id = f"doc{i:02d}"
        Image.new("RGB", (40, 50), "white").save(d / "images" / f"{doc_id}.jpg")
        destroyed = i >= 6
        rows.append({"doc_id": doc_id, "values": {"doc_type": types_[i % 4], "amount": "10.00"},
                     "unreadable": ["amount"] if destroyed else [], "degradation": "blur:6" if destroyed else None,
                     "image_path": f"data/testset/images/{doc_id}.jpg"})
    (d / "ground_truth.jsonl").write_text("\n".join(json.dumps(r) for r in rows) + "\n")


GOOD_RAW = json.dumps({
    "doc_type": {"value": "electricity_bill", "status": "read", "reason": None},
    "issuer": {"value": "Fake Power Ltd", "status": "read", "reason": None},
    "amount": {"value": "Rs. 10.00", "status": "read", "reason": None},
    "due_date": {"value": "15-01-2027", "status": "read", "reason": None},
    "action": {"value": "Pay the bill", "status": "read", "reason": None},
    "penalty": {"value": None, "status": "absent", "reason": None},
})


def _install_stubs(monkeypatch, fail_once: set, real_pipeline: bool = False, raw: str = GOOD_RAW):
    from padhke_sunao import patram_client
    from padhke_sunao.schema import DocResult, ExtractedField, FieldStatus

    torch = types.ModuleType("torch")
    torch.cuda = types.SimpleNamespace(is_available=lambda: True, device_count=lambda: 1,
                                       get_device_name=lambda i: "FakeT4", empty_cache=lambda: None,
                                       memory_allocated=lambda: 0)
    monkeypatch.setitem(sys.modules, "torch", torch)

    class FakeHF:
        response = GOOD_RAW

        def __init__(self, model_id="default", load_in_4bit=True):
            self.load_in_4bit = load_in_4bit

        def generate(self, image_path, prompt):
            return FakeHF.response

    FakeHF.response = raw
    monkeypatch.setattr(patram_client, "HFBackend", FakeHF, raising=False)

    def run_document(image_path, client, langs=("gu", "hi"), today=None, doc_id=None):
        assert Path(image_path).exists()
        if doc_id in fail_once:
            fail_once.discard(doc_id)
            raise RuntimeError("CUDA out of memory (fake)")
        st = FieldStatus.UNCLEAR if doc_id in ("doc06", "doc07") else FieldStatus.READ
        r = DocResult(doc_id, {"amount": ExtractedField("amount", "10.00" if st is FieldStatus.READ else None, st)},
                      raw_model_output='{"amount": "10.00"}')
        return types.SimpleNamespace(result=r, summaries={l: f"{l} text {doc_id}" for l in langs})

    if real_pipeline:  # TL-1's real run_document + real tts (no reference voice -> returns None)
        _install_ipython(monkeypatch)
        return
    pipe = types.ModuleType("padhke_sunao.pipeline")
    pipe.run_document = run_document
    pipe.PipelineOutput = types.SimpleNamespace
    monkeypatch.setitem(sys.modules, "padhke_sunao.pipeline", pipe)

    def synthesize(text, lang, out_path):
        if lang == "hi":
            return None  # TTS failure must be skipped cleanly
        Path(out_path).write_bytes(b"RIFF....WAVE")
        return out_path

    tts = types.ModuleType("padhke_sunao.tts")
    tts.synthesize = synthesize
    monkeypatch.setitem(sys.modules, "padhke_sunao.tts", tts)

    _install_ipython(monkeypatch)


def _install_ipython(monkeypatch):
    ipy = types.ModuleType("IPython")
    disp = types.ModuleType("IPython.display")
    disp.Markdown = str
    disp.display = lambda *a, **k: None
    monkeypatch.setitem(sys.modules, "IPython", ipy)
    monkeypatch.setitem(sys.modules, "IPython.display", disp)


FAKE_TTS = textwrap.dedent('''
    from pathlib import Path
    def synthesize(text, lang, out_path):
        if lang == "hi":
            import logging
            logging.getLogger("fake_tts").error("fake Sooktam failure for hi")
            return None  # TTS failure must be skipped cleanly
        Path(out_path).write_bytes(b"RIFF" + b"0" * 100)
        return out_path
''')
# Tests never build the venv: the worker runs with this interpreter and a fake synthesize from the clone.
TEST_OVERRIDES = {"TTS_PYTHON": repr(sys.executable), "TTS_SYNTH": repr("fake_tts:synthesize")}


def _run_cells(ns: dict, overrides: dict | None = None):
    overrides = TEST_OVERRIDES if overrides is None else overrides
    for c in _nb()["cells"]:
        if c["cell_type"] != "code":
            continue
        src = "".join(c["source"])
        if src.startswith("# CONFIG"):
            lines = src.splitlines()
            for k, v in overrides.items():
                idx = [i for i, l in enumerate(lines) if l.startswith(f"{k} =")]
                assert idx, f"config has no {k}"
                lines[idx[0]] = f"{k} = {v}"
            src = "\n".join(lines)
        src = "\n".join("pass" if l.lstrip().startswith("!") else l for l in src.splitlines())
        exec(compile(src, "<nb>", "exec"), ns)


def _setup_clone(tmp_path):
    work = tmp_path / "kaggle_working"
    work.mkdir()
    clone = work / "padhke-sunao"
    # Local stand-in for the GitHub repo: a copy of this working tree (plus fake TL-2 artefacts).
    subprocess.run(["git", "init", "-q", "-b", "main", str(clone)], check=True)
    subprocess.run(["cp", "-r", str(REPO / "padhke_sunao"), str(REPO / "app"), str(clone)], check=True)
    (clone / "evaluation").mkdir(exist_ok=True)
    (clone / "evaluation" / "__init__.py").write_text("")
    (clone / "evaluation" / "score.py").write_text(FAKE_SCORE)
    (clone / "fake_tts.py").write_text(FAKE_TTS)
    _make_gt(clone)
    subprocess.run(["git", "-C", str(clone), "-c", "user.email=t@t", "-c", "user.name=t", "add", "-A"], check=True)
    subprocess.run(["git", "-C", str(clone), "-c", "user.email=t@t", "-c", "user.name=t", "commit", "-qm", "x"],
                   check=True)
    return work


@pytest.mark.skipif(subprocess.run(["git", "--version"], capture_output=True).returncode != 0, reason="no git")
def test_notebook_runs_end_to_end_on_stubs(tmp_path, monkeypatch, capsys):
    import zipfile

    work = _setup_clone(tmp_path)
    fail_once = {"doc03"}
    _install_stubs(monkeypatch, fail_once)
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(sys, "path", list(sys.path))
    # Run once ("session 1"), then again ("Run all" after a crash) -> nothing is redone.
    _run_cells({"__name__": "__main__"})
    out = work / "padhke_results"
    lines = [json.loads(l) for l in (out / "results.jsonl").read_text().splitlines()]
    ids = [l["doc_id"] for l in lines]
    assert sorted(ids) == [f"doc{i:02d}" for i in range(8)]
    # doc03 failed in the batch -> recorded as all-UNCLEAR by finalize, never as a value
    doc03 = next(l for l in lines if l["doc_id"] == "doc03")
    assert all(f["status"] == "unclear" and f["value"] is None for f in doc03["fields"].values())

    z = zipfile.ZipFile(work / "padhke_results.zip")
    names = set(z.namelist())
    for must in ("results.jsonl", "summaries.json", "metrics.json", "report.md", "per_field.csv", "run_info.json",
                 "tts_report.json",
                 "ground_truth.jsonl", "images/doc00.jpg"):
        assert must in names, must
    gu = {n for n in names if n.startswith("audio/") and n.endswith("_gu.wav")}
    # 4 doc types + 2 destroyed docs, minus doc03 (the only clean legal notice) whose pipeline call failed
    assert len(gu) == 5 and "audio/doc03_gu.wav" not in gu
    assert not any(n.endswith("_hi.wav") for n in names)  # failed TTS -> skipped, no crash
    assert json.loads(z.read("metrics.json"))["n_docs"] == 8
    info = json.loads(z.read("run_info.json"))
    assert info["sample"] is False and info["load_in_4bit"] is True

    monkeypatch.chdir(tmp_path)  # on Kaggle WORK is the absolute /kaggle/working
    _run_cells({"__name__": "__main__"})
    again = [json.loads(l)["doc_id"] for l in (out / "results.jsonl").read_text().splitlines()]
    assert again == ids  # resume-safe: nothing re-run or duplicated
    assert "documents in results" in capsys.readouterr().out


@pytest.mark.skipif(subprocess.run(["git", "--version"], capture_output=True).returncode != 0, reason="no git")
def test_notebook_runs_with_real_tl1_pipeline(tmp_path, monkeypatch, capsys):
    """Same dry run, but through TL-1's real run_document/tts (only HFBackend and torch are faked)."""
    import zipfile

    work = _setup_clone(tmp_path)
    _install_stubs(monkeypatch, set(), real_pipeline=True)
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(sys, "path", list(sys.path))
    _run_cells({"__name__": "__main__"})
    out = capsys.readouterr().out
    assert "SMOKE TEST PASSED" in out and "estimate for 8 remaining docs" in out and "Fake Power Ltd" in out
    z = zipfile.ZipFile(work / "padhke_results.zip")
    rows = [json.loads(l) for l in z.read("results.jsonl").decode().splitlines()]
    assert len(rows) == 8
    assert rows[0]["fields"]["amount"] == {"name": "amount", "value": "10.00", "status": "read", "reason": None}
    summaries = json.loads(z.read("summaries.json"))
    assert set(summaries["doc00"]) == {"gu", "hi"} and summaries["doc00"]["gu"]
    info = json.loads(z.read("run_info.json"))
    assert info["today"] and info["timings_s"]["smoke_doc_s"] >= 0


@pytest.mark.skipif(subprocess.run(["git", "--version"], capture_output=True).returncode != 0, reason="no git")
@pytest.mark.parametrize("raw", ["{}", "", "I cannot see any document."])
def test_notebook_smoke_test_stops_on_broken_model_output(tmp_path, monkeypatch, capsys, raw):
    work = _setup_clone(tmp_path)
    _install_stubs(monkeypatch, set(), real_pipeline=True, raw=raw)
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(sys, "path", list(sys.path))
    with pytest.raises(RuntimeError, match="SMOKE TEST FAILED"):
        _run_cells({"__name__": "__main__"})
    out = capsys.readouterr().out
    assert "SMOKE TEST FAILED" in out and "LOAD_IN_4BIT = False" in out and "patram_client.py" in out
    assert "doc00" in out  # the smoke doc = first clean electricity bill
    assert not (work / "padhke_results" / "results.jsonl").exists()  # no batch run happened


def test_smoke_check_and_pick():
    from app import batch
    from padhke_sunao.schema import DocResult, ExtractedField, FieldStatus, GroundTruth

    gts = [GroundTruth("a", {"doc_type": "electricity_bill"}, ["amount"], "blur:6"),
           GroundTruth("b", {"doc_type": "bank_letter"}),
           GroundTruth("c", {"doc_type": "electricity_bill"})]
    assert batch.pick_smoke_doc(gts).doc_id == "c"
    assert batch.pick_smoke_doc(gts[:2]).doc_id == "b"
    ok = DocResult("c", {"amount": ExtractedField("amount", "1.00", FieldStatus.READ)}, raw_model_output='{"a":1}')
    assert batch.smoke_check(ok) == []
    bad = batch.abstain_result("c", "unparseable model output")
    bad.raw_model_output = "{}"
    probs = batch.smoke_check(bad)
    assert any("unparseable" in p for p in probs) and any("every field" in p for p in probs)
    assert batch.smoke_check(DocResult("c", raw_model_output=None))


@pytest.mark.skipif(subprocess.run(["git", "--version"], capture_output=True).returncode != 0, reason="no git")
def test_notebook_text_only_when_tts_env_unavailable(tmp_path, monkeypatch, capsys):
    """No TTS_PYTHON under pytest -> f1 refuses to build a venv -> text-only demo, notebook still finishes."""
    import zipfile

    work = _setup_clone(tmp_path)
    _install_stubs(monkeypatch, set(), real_pipeline=True)
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(sys, "path", list(sys.path))
    _run_cells({"__name__": "__main__"}, overrides={})
    out = capsys.readouterr().out
    assert "text-only demo" in out and "TTS ready: False" in out
    names = zipfile.ZipFile(work / "padhke_results.zip").namelist()
    assert "results.jsonl" in names and not any(n.endswith(".wav") for n in names)
