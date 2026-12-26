"""Security regression: the Gradio demo must not expose the whole repository through allowed_paths."""
from pathlib import Path

import pytest

from app.cache import load_cache

REPO = Path(__file__).resolve().parent.parent
SAMPLE = REPO / "data" / "kaggle_results_sample"


def _launch_kwargs(monkeypatch, results):
    pytest.importorskip("gradio")
    import app.demo as demo

    launched = {}

    class FakeUI:
        def launch(self, **kw):
            launched.update(kw)

    monkeypatch.setattr(demo, "build_ui", lambda *a, **k: FakeUI())
    demo.main(["--results", str(results)])
    return launched


def test_allowed_paths_exclude_repo_root_and_git(monkeypatch):
    gr = pytest.importorskip("gradio")
    from gradio import utils

    kw = _launch_kwargs(monkeypatch, SAMPLE)
    allowed = kw["allowed_paths"]
    assert str(REPO) not in allowed
    for secret in (REPO / ".git" / "config", REPO / "README.md", REPO / "requirements.txt",
                   SAMPLE / "results.jsonl", SAMPLE / "run_info.json"):
        ok, _ = utils.is_allowed_file(secret, blocked_paths=[], allowed_paths=allowed, created_paths=[])
        assert not ok, f"{secret} would be served by gradio"


def test_allowed_paths_still_cover_every_document_media_file(monkeypatch):
    pytest.importorskip("gradio")
    from gradio import utils

    kw = _launch_kwargs(monkeypatch, SAMPLE)
    cache = load_cache(SAMPLE)
    media = [p for d in cache.docs for p in (d.image, *d.audio.values()) if p]
    assert media
    for p in media:
        ok, _ = utils.is_allowed_file(Path(p).resolve(), blocked_paths=[], allowed_paths=kw["allowed_paths"],
                                      created_paths=[])
        assert ok, p
