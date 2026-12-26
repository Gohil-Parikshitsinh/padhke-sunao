"""Security regression: the Gradio demo caps upload size (gradio's default is unlimited)."""
from pathlib import Path

import pytest

SAMPLE = Path(__file__).resolve().parent.parent / "data" / "kaggle_results_sample"


def test_launch_sets_max_file_size(monkeypatch):
    gr = pytest.importorskip("gradio")
    import inspect

    import app.demo as demo

    if "max_file_size" not in inspect.signature(gr.Blocks.launch).parameters:
        pytest.skip("installed gradio has no max_file_size")
    launched = {}

    class FakeUI:
        def launch(self, **kw):
            launched.update(kw)

    monkeypatch.setattr(demo, "build_ui", lambda *a, **k: FakeUI())
    demo.main(["--results", str(SAMPLE)])
    assert launched.get("max_file_size") == demo.MAX_UPLOAD
    try:
        from gradio.utils import _parse_file_size  # private helper; skip the size check if it moves
    except ImportError:
        return
    assert 0 < _parse_file_size(launched["max_file_size"]) <= 50 * 1024 * 1024
