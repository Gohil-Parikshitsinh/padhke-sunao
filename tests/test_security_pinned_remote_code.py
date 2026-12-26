"""Security regression: Sooktam-2 remote code (trust_remote_code + the f5_tts src/ snapshot) is revision-pinned."""
import re
import sys
import types
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent


def test_sooktam_revision_is_a_full_commit_and_matches_refvoice_pin():
    from padhke_sunao import refvoice, tts

    assert re.fullmatch(r"[0-9a-f]{40}", tts.SOOKTAM_REVISION)
    assert refvoice.SOOKTAM_HI_REF.repo_id == tts.SOOKTAM_MODEL_ID
    assert refvoice.SOOKTAM_HI_REF.revision == tts.SOOKTAM_REVISION


def test_sooktam_model_load_passes_revision(monkeypatch):
    from padhke_sunao import tts

    seen = {}

    def fake_from_pretrained(mid, **kw):
        seen["mid"], seen["kw"] = mid, kw
        return object()

    tf = types.ModuleType("transformers")
    tf.AutoModel = types.SimpleNamespace(from_pretrained=fake_from_pretrained)
    monkeypatch.setitem(sys.modules, "transformers", tf)
    tts.reset_cache()
    try:
        tts._load_model()
    finally:
        tts.reset_cache()
    assert seen["mid"] == tts.SOOKTAM_MODEL_ID
    assert seen["kw"].get("trust_remote_code") is True
    assert seen["kw"].get("revision") == tts.SOOKTAM_REVISION


def test_notebook_snapshot_download_is_pinned():
    from padhke_sunao import tts

    sys.path.insert(0, str(REPO / "notebooks"))
    try:
        import build_notebook
    finally:
        sys.path.pop(0)
    for src in (build_notebook.TTSENV, (REPO / "notebooks" / "kaggle_batch_run.ipynb").read_text(encoding="utf-8")):
        calls = re.findall(r"snapshot_download\(([^)]*)", src)
        assert calls, "snapshot_download call not found"
        assert all("revision=SOOKTAM_REVISION" in c for c in calls)
        assert f'SOOKTAM_REVISION = \\"{tts.SOOKTAM_REVISION}\\"' in src or \
            f'SOOKTAM_REVISION = "{tts.SOOKTAM_REVISION}"' in src
        assert "__SOOKTAM_REVISION__" not in src
