"""Security regression: MCP/API read_document only hands real, size-capped image files to the model and never
reveals whether a host path exists or what it is."""
from pathlib import Path

import pytest
from PIL import Image

from app import docview, mcp_tools
from app.cache import DemoDoc, load_cache
from padhke_sunao.parser import parse_model_output

SAMPLE = Path(__file__).resolve().parent.parent / "data" / "kaggle_results_sample"


@pytest.fixture
def seen(tmp_path):
    calls = []
    cache = load_cache(SAMPLE)

    def runner(p):
        calls.append(p)
        return DemoDoc("live", parse_model_output("live", '{"doc_type": "bank_letter"}'), {}, {}, p)

    mcp_tools.configure(cache, docview.cache_today(cache), runner)
    yield calls
    mcp_tools.configure(cache, docview.cache_today(cache), None)


def test_real_photo_is_read(tmp_path, seen):
    photo = tmp_path / "bill.jpg"
    Image.new("RGB", (40, 60), "white").save(photo)
    r = mcp_tools.read_document(str(photo))
    assert "error" not in r and r["doc_type"] == "bank_letter"
    assert seen == [str(photo.resolve())]


def test_rejections_share_one_generic_error_and_never_reach_the_model(tmp_path, seen):
    text = tmp_path / "notes.txt"
    text.write_text("secret")
    fake_jpg = tmp_path / "id_rsa.jpg"
    fake_jpg.write_text("-----BEGIN KEY-----")
    big = tmp_path / "huge.png"
    Image.new("RGB", (8, 8)).save(big)
    with open(big, "ab") as f:
        f.truncate(mcp_tools.MAX_READ_BYTES + 1)
    bad = [str(tmp_path / "missing.jpg"), str(text), str(fake_jpg), str(big), str(tmp_path), "/etc/hostname", "",
           "../../../../etc/passwd"]
    errors = {mcp_tools.read_document(p).get("error") for p in bad}
    assert errors == {mcp_tools.READ_ERROR}
    assert seen == []
    assert "No such file" not in mcp_tools.READ_ERROR and "Unidentified" not in mcp_tools.READ_ERROR


def test_runner_failure_does_not_leak_exception_text(tmp_path):
    photo = tmp_path / "p.png"
    Image.new("RGB", (10, 10)).save(photo)
    cache = load_cache(SAMPLE)

    def boom(p):
        raise RuntimeError("CUDA error at /home/someone/private/path")

    mcp_tools.configure(cache, docview.cache_today(cache), boom)
    try:
        r = mcp_tools.read_document(str(photo))
    finally:
        mcp_tools.configure(cache, docview.cache_today(cache), None)
    assert r["error"] == mcp_tools.READ_ERROR and "private" not in r["error"]
