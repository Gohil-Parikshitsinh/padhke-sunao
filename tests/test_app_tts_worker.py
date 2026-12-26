"""Isolated-venv TTS path: worker (fake synthesize, success + failure), subprocess runner, notebook wiring."""
import json
import subprocess
import sys
import textwrap
from pathlib import Path

from app import batch, tts_worker

REPO = Path(__file__).resolve().parent.parent


def _fake(tmp_path):
    def synth(text, lang, out_path):
        if lang == "hi":
            import logging

            logging.getLogger("padhke_sunao.tts").error("TTS failed (lang=hi): reference voice clip missing")
            return None
        if lang == "en":
            raise RuntimeError("boom")
        Path(out_path).write_bytes(b"RIFF" + b"0" * 100)
        return out_path
    return synth


def test_run_jobs_success_failure_and_report(tmp_path):
    jobs = [{"text": "નમસ્તે", "lang": "gu", "out_path": str(tmp_path / "a_gu.wav")},
            {"text": "नमस्ते", "lang": "hi", "out_path": str(tmp_path / "a_hi.wav")},
            {"text": "hi", "lang": "en", "out_path": str(tmp_path / "a_en.wav")}]
    rep = tmp_path / "report.json"
    r = tts_worker.run_jobs(jobs, _fake(tmp_path), rep, log=lambda *a, **k: None)
    on_disk = json.loads(rep.read_text())
    assert on_disk == r and r["done"] and r["ok"] == 1 and r["failed"] == 2
    assert [j["ok"] for j in r["jobs"]] == [True, False, False]
    assert "reference voice clip missing" in r["jobs"][1]["error"]  # reason from the log, not just "None"
    assert "boom" in r["jobs"][2]["error"]


def test_worker_cli_with_fake_synth_module(tmp_path):
    (tmp_path / "fake_mod.py").write_text(textwrap.dedent('''
        from pathlib import Path
        def synthesize(text, lang, out_path):
            if lang == "hi":
                return None
            Path(out_path).write_bytes(b"RIFF" + b"0" * 100)
            return out_path
    '''))
    jobs = tmp_path / "jobs.json"
    jobs.write_text(json.dumps([{"text": "x", "lang": "gu", "out_path": str(tmp_path / "g.wav")},
                                {"text": "y", "lang": "hi", "out_path": str(tmp_path / "h.wav")}]))
    env = {"PYTHONPATH": f"{REPO}:{tmp_path}", "PATH": "/usr/bin:/bin"}
    r = subprocess.run([sys.executable, "-m", "app.tts_worker", "--jobs", str(jobs), "--report",
                        str(tmp_path / "rep.json"), "--synth", "fake_mod:synthesize"],
                       cwd=REPO, env=env, capture_output=True, text=True)
    assert r.returncode == 0, r.stderr
    rep = json.loads((tmp_path / "rep.json").read_text())
    assert rep["ok"] == 1 and rep["failed"] == 1 and "OK   g.wav" in r.stdout
    # unimportable synth (e.g. a dependency missing in the venv) -> every job failed, still exit 0 + report
    r2 = subprocess.run([sys.executable, "-m", "app.tts_worker", "--jobs", str(jobs), "--report",
                         str(tmp_path / "rep2.json"), "--synth", "no_such_module:synthesize"],
                        cwd=REPO, env=env, capture_output=True, text=True)
    rep2 = json.loads((tmp_path / "rep2.json").read_text())
    assert r2.returncode == 0 and rep2["ok"] == 0 and "cannot import" in rep2["jobs"][0]["error"]
    bad = tmp_path / "bad.json"
    bad.write_text("not json")
    assert tts_worker.main(["--jobs", str(bad), "--report", str(tmp_path / "r3.json")]) == 2


def test_run_tts_worker_end_to_end_timeout_and_missing_python(tmp_path):
    (tmp_path / "slow_mod.py").write_text(textwrap.dedent('''
        import time
        from pathlib import Path
        def synthesize(text, lang, out_path):
            if "slow" in text:
                time.sleep(30)
            Path(out_path).write_bytes(b"RIFF" + b"0" * 100)
            return out_path
    '''))
    out = tmp_path / "res"
    out.mkdir()
    (out / batch.SUMMARIES).write_text(json.dumps({"d1": {"gu": "fast", "hi": "slow"}, "d2": {"gu": ""}}))
    jobs, no_text = batch.build_tts_jobs(["d1", "d2"], out, langs=("gu", "hi"))
    assert len(jobs) == 2 and len(no_text) == 2
    env = {"PYTHONPATH": f"{REPO}:{tmp_path}", "PATH": "/usr/bin:/bin"}
    lines = []
    r = batch.run_tts_worker(sys.executable, jobs, tmp_path / "w", cwd=REPO, env=env, timeout_s=8,
                             synth_spec="slow_mod:synthesize", log=lines.append)
    assert r["timed_out"] and r["made"] == ["d1_gu.wav"] and "timeout" in r["skipped"][0]
    assert any("OK   d1_gu.wav" in l for l in lines)  # streamed worker log
    r = batch.run_tts_worker("/nonexistent/python", jobs, tmp_path / "w2", cwd=REPO, timeout_s=5, log=lines.append)
    assert r["made"] == [] and len(r["skipped"]) == 2  # never raises


def test_notebook_builds_isolated_tts_env():
    sys.path.insert(0, str(REPO / "notebooks"))
    import build_notebook

    nb = json.loads((REPO / "notebooks" / "kaggle_batch_run.ipynb").read_text())
    code = "\n".join("".join(c["source"]) for c in nb["cells"] if c["cell_type"] == "code")
    for s in (build_notebook.STEPS["ttsenv"], "-m\", \"venv\", \"--system-site-packages\"", "/kaggle/tmp/ttsenv",
              "requirements-tts.txt", "bharatgenai/sooktam2", "src/**", "app.tts_worker", "run_tts_worker",
              "TTS_TIMEOUT_MIN", "TTS_PIN_TORCH", "text-only demo", "PYTHONPATH"):
        assert s in code, s
    order = [build_notebook.STEPS[k] for k in ("free", "refvoice", "ttsenv", "tts", "zip")]
    assert [code.index(m) for m in order] == sorted(code.index(m) for m in order)
    assert "from padhke_sunao.tts import" not in code  # TTS never imported into the Patram kernel
    tts_req = (REPO / "requirements-tts.txt").read_text()
    gpu_req = (REPO / "requirements-gpu.txt").read_text()
    assert "transformers==4.41.2" in tts_req and "transformers==4.57.6" in gpu_req
    assert "indic-unified-parser" in tts_req and not any(l.split("=")[0] in ("torch", "torchaudio") for l in tts_req.splitlines())


def test_gitignore_keeps_generated_audio_out():
    gi = (REPO / ".gitignore").read_text()
    assert "/data/kaggle_results/**/*.wav" in gi
