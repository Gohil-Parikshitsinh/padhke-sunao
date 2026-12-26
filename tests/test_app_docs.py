"""Docs: fill_writeup replaces every placeholder from a fake metrics.json; write-up length; key docs exist."""
import json
import re
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
DOCS = REPO / "docs"
sys.path.insert(0, str(DOCS))
import fill_writeup  # noqa: E402

FAKE_METRICS = {
    "n_docs": 40, "n_fields": 200, "coverage": 0.82, "accuracy_when_read": 0.995, "silent_error_rate": 0.005,
    "abstention_rate": 0.18, "unreadable_recall": 0.93, "latency_mean_s": 11.24,
    "by_split": {s: {"coverage": 0.8, "silent_error_rate": 0.01} for s in ("clean", "mild", "destructive")},
    "baseline": {"silent_error_rate": 0.12},
}
# Same layout as TL-2's evaluation.score metrics.json
FAKE_TL2_METRICS = {
    "overall": {"n_docs": 40, "n_slots": 240, "silent_error_rate": 0.004, "coverage": 0.81, "abstention_recall": 0.95,
                "n_silent_errors": 1, "unnecessary_abstention_rate": 0.1, "latency_mean_s": 9.87},
    "by_degradation": {b: {"coverage": 0.7, "silent_error_rate": 0.0} for b in ("clean", "mild", "destructive")},
    "no_rules": {"overall": {"silent_error_rate": 0.09}},
    "missing_docs": [], "silent_errors": [],
}
FAKE_RUN = {"gpu": ["Tesla T4", "Tesla T4"], "model_id": "bharatgen/patram-fake", "load_in_4bit": True, "commit": "abc"}


def test_template_has_placeholders():
    names = set(m.group(1) for m in fill_writeup.PLACEHOLDER.finditer((DOCS / "writeup.md").read_text()))
    assert {"SILENT_ERROR_RATE", "COVERAGE", "N_DOCS", "UNREADABLE_CAUGHT"} <= names
    assert names <= set(fill_writeup.ALIASES), names - set(fill_writeup.ALIASES)


def test_fill_replaces_all_placeholders(tmp_path):
    m = tmp_path / "metrics.json"
    m.write_text(json.dumps(FAKE_METRICS))
    (tmp_path / "run_info.json").write_text(json.dumps(FAKE_RUN))
    out = tmp_path / "w.md"
    rc = fill_writeup.main(["--metrics", str(m), "--out", str(out), "--strict"])
    text = out.read_text()
    assert rc == 0
    assert "{{" not in text and "}}" not in text
    assert "0.5%" in text and "82.0%" in text and "93.0%" in text and "12.0%" in text
    assert "Tesla T4" in text and "4-bit" in text and "11.2" in text


def test_fill_reports_missing_and_strict_fails(tmp_path):
    m = tmp_path / "metrics.json"
    m.write_text(json.dumps({"coverage": 0.5}))
    out = tmp_path / "w.md"
    assert fill_writeup.main(["--metrics", str(m), "--out", str(out)]) == 0
    assert fill_writeup.main(["--metrics", str(m), "--out", str(out), "--strict"]) == 1
    assert "50.0%" in out.read_text() and "{{SILENT_ERROR_RATE}}" in out.read_text()


def test_fill_lookup_rules():
    text, missing = fill_writeup.fill("{{a.b|pct0}} {{DEEP}} {{NOPE}} {{x|int}}", {"a": {"b": 0.256}, "z": {"deep": 3}, "x": 4.6})
    assert text == "26% 3 {{NOPE}} 5" and missing == ["NOPE"]


def test_fill_cli_runs_as_script(tmp_path):
    m = tmp_path / "metrics.json"
    m.write_text(json.dumps(FAKE_METRICS))
    r = subprocess.run([sys.executable, str(DOCS / "fill_writeup.py"), "--metrics", str(m), "--out", str(tmp_path / "o.md")],
                       capture_output=True, text=True)
    assert r.returncode == 0, r.stderr


def test_writeup_fits_two_pages():
    words = len(re.findall(r"\w+", (DOCS / "writeup.md").read_text()))
    assert words <= 1250, f"write-up has {words} words; keep it to 2 printed pages"


def test_video_script_and_submission_and_readme():
    vs = (DOCS / "video_script.md").read_text()
    assert "0:00-0:20" in vs and "UNCLEAR" in vs and "2:55" in vs
    sub = (DOCS / "submission.md").read_text()
    for s in ("Title", "Tagline", "Short description", "Long description", "Track 3", "Tech stack", "Links"):
        assert s in sub
    readme = (REPO / "README.md").read_text()
    for s in ("python -m app.demo --results data/kaggle_results", "kaggle_batch_run.ipynb", "GPU T4 x2",
              "Data policy", "License", "TBD"):
        assert s in readme


def test_fill_with_tl2_layout():
    text, missing = fill_writeup.fill((DOCS / "writeup.md").read_text(), FAKE_TL2_METRICS, FAKE_RUN)
    assert missing == [], missing
    assert "**0.4%**" in text and "99.6%" in text and "95.0%" in text and "9.9" in text and "9.0%" in text
