"""Generate notebooks/kaggle_batch_run.ipynb (the ONE real-model run on a free Kaggle GPU).

    python notebooks/build_notebook.py

Do not hand-edit the .ipynb; edit this script and regenerate. The pip install cell is built from
requirements-gpu.txt so the two never drift apart. All real logic lives in app/batch.py (unit-tested);
the cells only wire it to Patram (HFBackend), TL-1's pipeline/TTS and TL-2's scorer.
"""
from __future__ import annotations

import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parent
OUT = HERE / "kaggle_batch_run.ipynb"
DEFAULT_REPO_URL = "https://github.com/Gohil-Parikshitsinh/padhke-sunao"

# Step markers: tests check that every one of these appears in the notebook.
STEPS = {
    "install": "# STEP a: install dependencies",
    "clone": "# STEP b: clone the repository",
    "load": "# STEP c: load Patram 1.5 once",
    "smoke": "# STEP c2: smoke test on ONE clean document",
    "batch": "# STEP d: run every test document (resume-safe)",
    "score": "# STEP e: score with the evaluation harness",
    "free": "# STEP e2: free GPU memory before TTS",
    "refvoice": "# STEP f0: reference voices (open, consented speech data)",
    "ttsenv": "# STEP f1: isolated TTS environment (venv with Sooktam-2's own stack)",
    "tts": "# STEP f: speak the demo subset (Gujarati + Hindi)",
    "zip": "# STEP g: zip everything for download",
    "timing": "# STEP h: timing summary",
}

INTRO = """# Padhke Sunao - one-shot Patram 1.5 batch run (Kaggle)

This notebook does the **only** real-model run for the submission. It reads all 40 synthetic test documents with
**Patram 1.5**, scores the results, speaks a small demo subset with **Sooktam-2**, and packs everything into
`/kaggle/working/padhke_results.zip`.

## Before you press Run
1. **Settings -> Accelerator -> GPU T4 x2.** (Any CUDA GPU with >= 15 GB works; 4-bit loading needs about 6 GB.)
2. **Settings -> Internet -> On** (needed to clone the repo and download the models).
3. **Patram 1.5 is gated on Hugging Face.** Log in to huggingface.co, open
   https://huggingface.co/bharatgenai/Patram1.5-7B and https://huggingface.co/bharatgenai/sooktam2 and accept the
   conditions. Create a *read* token (Settings -> Access Tokens) and add it in Kaggle as a secret named **`HF_TOKEN`**
   (Add-ons -> Secrets -> Add, then tick it for this notebook).
4. **Voice:** Sooktam-2 clones a reference voice. By default step f0 downloads one pinned, sha256-checked clip per
   language from openly licensed, consented speech data (Hindi: Sooktam-2's own sample prompt; Gujarati: Google's
   CC BY-SA 4.0 OpenSLR SLR78 corpus; credits in the README and in `voice_credits.json` in the zip). Optional: to use
   your own voice instead, record 3-10 s clean mono WAVs reading the sentences in `padhke_sunao/tts.py`
   (`SOOKTAM_REF_TEXT`), name them `ref_gu.wav` / `ref_hi.wav`, upload as a Kaggle dataset and set `REF_VOICE_DIR`.
   If no voice is available the run still completes; only the audio clips are skipped. Never use a third party's voice.
5. Check `REPO_URL` in the config cell below.
6. **Run -> Run all.** Expect roughly 35-75 minutes: each document is 1 extraction call plus up to 2 short
   "verify before speaking" calls (amount and due date are re-read; the smoke test in step c2 prints a measured
   estimate). The timing summary at the end tells you exactly.

## If something stops
* The run is **resume-safe**: every finished document is written to `results.jsonl` immediately.
  Just **Run all** again; finished documents are skipped.
* If the session died, results live in `/kaggle/working/padhke_results/`. If that folder is gone (new session),
  upload a previous partial `padhke_results.zip` as a dataset and set `RESUME_ZIP` to its path.
* Out of GPU memory: keep `LOAD_IN_4BIT = True` (default).
* **Smoke test failed (step c2):** follow the printed instructions (usually `LOAD_IN_4BIT = False`), then Run all again.
* TTS failing does **not** break anything: clips are skipped and the text summaries are still in the zip.
* Speech runs in its **own** Python environment (step f1): Sooktam-2 needs `transformers==4.41.2` and its own
  `f5_tts` code, Patram needs 4.57.6. The venv reuses Kaggle's torch, so nothing big is downloaded twice.

## After it finishes
Download `padhke_results.zip` (right panel -> Output), unzip it into `data/kaggle_results/` in the repo, then run
`python -m app.demo --results data/kaggle_results` and `python docs/fill_writeup.py --metrics data/kaggle_results/metrics.json`.
"""

CONFIG = '''# CONFIG - the only cell you may need to edit
import os, sys, time, json, datetime
REPO_URL = "%s"
BRANCH = "main"
MODEL_ID = None          # None = HFBackend default (TL-1). Override with a Hugging Face model id if needed.
# LOAD_IN_4BIT: True (default) = 4-bit NF4 via bitsandbytes, about 6 GB GPU memory, fits one T4.
#               False = fp16 on T4 / bf16 on newer GPUs, about 16 GB (spread over both T4s), slower to load.
#               Switch to False if the smoke test (step c2) fails, then re-run from step c.
LOAD_IN_4BIT = True
SMOKE_TEST = True        # step c2: try ONE clean document first and stop if the output is broken. False on re-runs.
LANGS = ("gu", "hi")
TODAY = None             # None = today's date. Set "YYYY-MM-DD" to re-run with the same date rules as an earlier run.
REF_VOICE_DIR = None     # e.g. "/kaggle/input/padhke-voices" containing ref_gu.wav / ref_hi.wav (see instructions)
AUTO_REF_VOICE = True    # step f0: download the pinned open-licence reference clips when no own clip is given
DEMO_DOC_IDS = None      # None = auto: one clean doc per type + two destroyed docs. Or a list of doc_ids.
RUN_TTS = True
# Speech runs in an isolated venv (step f1) because Sooktam-2 pins transformers==4.41.2 and Patram needs 4.57.6.
TTS_VENV_DIR = "/kaggle/tmp/ttsenv" if os.path.isdir("/kaggle") else None   # None -> <work dir>/ttsenv
TTS_PIN_TORCH = False    # True = also install torch/torchaudio 2.6.0 inside the venv (only if f1/f fail on torchaudio)
TTS_TIMEOUT_MIN = 40     # hard limit for all speech jobs; on timeout the finished clips are kept
TTS_PYTHON = None        # advanced: an existing interpreter with Sooktam-2's stack -> skip building the venv
TTS_SYNTH = "padhke_sunao.tts:synthesize"   # function the worker calls (same signature as tts.synthesize)
RESUME_ZIP = None        # path to an earlier padhke_results.zip (uploaded as a Kaggle dataset) to resume from

TODAY_DATE = datetime.date.fromisoformat(TODAY) if TODAY else datetime.date.today()
WORK = "/kaggle/working" if os.path.isdir("/kaggle/working") else os.path.abspath("kaggle_working")
REPO_DIR = os.path.join(WORK, "padhke-sunao")
OUT_DIR = os.path.join(WORK, "padhke_results")
ZIP_PATH = os.path.join(WORK, "padhke_results.zip")
os.makedirs(OUT_DIR, exist_ok=True)
TIMINGS = {}
T_START = time.time()
print("work dir:", WORK)
''' % DEFAULT_REPO_URL

CLONE = STEPS["clone"] + '''
import subprocess
t0 = time.time()
if os.path.isdir(os.path.join(REPO_DIR, ".git")):
    subprocess.run(["git", "-C", REPO_DIR, "pull", "--ff-only"], check=False)
else:
    subprocess.run(["git", "clone", "--depth", "1", "-b", BRANCH, REPO_URL, REPO_DIR], check=True)
os.chdir(REPO_DIR)
sys.path.insert(0, REPO_DIR)
COMMIT = subprocess.run(["git", "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip()
print("repo at", REPO_DIR, "commit", COMMIT)
if RESUME_ZIP and os.path.exists(RESUME_ZIP) and not os.path.exists(os.path.join(OUT_DIR, "results.jsonl")):
    import zipfile
    zipfile.ZipFile(RESUME_ZIP).extractall(OUT_DIR)
    print("resumed from", RESUME_ZIP)
TIMINGS["clone_s"] = time.time() - t0
'''

DATA = '''# Test set: use the committed one, or regenerate it deterministically (TL-2 generator, seed 7)
t0 = time.time()
GT_PATH = "data/testset/ground_truth.jsonl"
if not os.path.exists(GT_PATH):
    subprocess.run([sys.executable, "-m", "datagen.generate", "--out", "data/testset", "--seed", "7"], check=True)
from app import batch
GTS = batch.load_ground_truth(GT_PATH)
print(len(GTS), "test documents;", len(batch.done_ids(OUT_DIR)), "already done")
TIMINGS["data_s"] = time.time() - t0
'''

LOAD = STEPS["load"] + '''
t0 = time.time()
try:
    from kaggle_secrets import UserSecretsClient
    os.environ.setdefault("HF_TOKEN", UserSecretsClient().get_secret("HF_TOKEN"))
except Exception:
    pass  # no secret configured -> public models only
import torch
print("CUDA:", torch.cuda.is_available(), [torch.cuda.get_device_name(i) for i in range(torch.cuda.device_count())])
from padhke_sunao.patram_client import PatramClient, HFBackend
_kw = {"load_in_4bit": LOAD_IN_4BIT}
if MODEL_ID:
    _kw["model_id"] = MODEL_ID
backend = HFBackend(**_kw)
client = PatramClient(backend)
TIMINGS["model_load_s"] = time.time() - t0
print(f"Patram loaded in {TIMINGS['model_load_s']:.0f}s (4-bit={LOAD_IN_4BIT})")
'''

SMOKE = STEPS["smoke"] + '''
from padhke_sunao.pipeline import run_document
from padhke_sunao.schema import FIELD_NAMES
if SMOKE_TEST:
    _g = batch.pick_smoke_doc(GTS)
    t0 = time.time()
    _po = run_document(os.path.join(REPO_DIR, _g.image_path), client, langs=LANGS, today=TODAY_DATE, doc_id=_g.doc_id)
    TIMINGS["smoke_doc_s"] = time.time() - t0
    print("smoke document:", _g.doc_id, _g.image_path)
    from padhke_sunao.parser import unpack_raw
    _extract_raw, _verify = unpack_raw(_po.result.raw_model_output)
    print("-" * 30, "raw model output (first 1500 chars)", "-" * 30)
    print((_extract_raw or "<EMPTY>")[:1500])
    if _verify:
        print("-" * 30, "verify before speaking (second reading)", "-" * 30)
        for _n, _v in _verify.items():
            print(f"{_n:>10}: first={_v.get('first_value')!r} second={_v.get('second_value')!r} "
                  f"-> {_v.get('outcome')} | answer: {str(_v.get('answer'))[:80]!r}")
    print("-" * 30, "parsed fields", "-" * 30)
    for _n in FIELD_NAMES:
        _f = _po.result.get(_n)
        print(f"{_n:>10}: {_f.status.value:<8} {_f.value!r:<40} {_f.reason or ''}")
    print("-" * 30, "Gujarati summary", "-" * 30)
    print(_po.summaries.get("gu", "<none>"))
    _left = len(GTS) - len(batch.done_ids(OUT_DIR))
    _calls = 1 + len(_verify or {})
    print(f"\\nsmoke doc took {TIMINGS['smoke_doc_s']:.1f}s for {_calls} model calls (1 extraction + "
          f"{_calls - 1} verification; each document makes up to 3) -> estimate for {_left} remaining docs: "
          f"{TIMINGS['smoke_doc_s'] * _left / 60:.1f} min (first call includes warm-up, so this is an upper bound)")
    _problems = batch.smoke_check(_po.result)
    if _problems:
        print("\\n" + "!" * 72)
        print("!!  SMOKE TEST FAILED - the notebook stops here so no GPU time is wasted on 40 bad documents")
        print("!" * 72)
        for _p in _problems:
            print("  - " + _p)
        print(f"""
WHAT TO CHANGE:
  1. In the CONFIG cell set  LOAD_IN_4BIT = {not LOAD_IN_4BIT}  and re-run from step c (Run -> Run all is fine).
     4-bit quantization can garble a vision model's output; half precision is the safe fallback.
  2. If it still fails: the processor call for Patram is UNVERIFIED (see the HFBackend notes in
     padhke_sunao/patram_client.py). HFBackend tries the chat-template call first and falls back to
     "template text + processor(images=...)". Send the raw output above to TL-1 so they can fix
     HFBackend._build_inputs or pin PATRAM_REVISION.
  3. If the output is empty with an error about access/401: accept the model conditions on Hugging Face and
     check the HF_TOKEN secret.""")
        raise RuntimeError("SMOKE TEST FAILED: " + "; ".join(_problems))
    print("\\nSMOKE TEST PASSED")
else:
    print("smoke test skipped (SMOKE_TEST = False)")
'''

BATCH = STEPS["batch"] + '''
from tqdm.auto import tqdm
from padhke_sunao.pipeline import run_document

def _on_error(doc_id, e):
    print(f"  ! {doc_id}: {type(e).__name__}: {e}")
    if "out of memory" in str(e).lower():
        torch.cuda.empty_cache()

stats = batch.run_batch(GTS, client, OUT_DIR, run_fn=run_document, repo_root=REPO_DIR, langs=LANGS,
                        today=TODAY_DATE, progress=lambda xs: tqdm(xs, desc="Patram"), on_error=_on_error)
TIMINGS["batch_s"] = TIMINGS.get("batch_s", 0) + stats["seconds"]
TIMINGS["docs_run_this_session"] = stats["ran"]
print(stats["ran"], "run,", stats["skipped"], "skipped (already done),", len(stats["errors"]), "errors")
if stats["errors"]:
    print("Re-run THIS cell once to retry the failed documents; whatever still fails is recorded as all-UNCLEAR.")
'''

FINALIZE = '''# Make the results folder complete: failed docs -> all-UNCLEAR (never a silent value), summaries.json, images
fin = batch.finalize(GTS, OUT_DIR, repo_root=REPO_DIR)
print("filled with abstain:", fin["filled_with_abstain"] or "none", "| summaries:", fin["n_summaries"])
'''

SCORE = STEPS["score"] + '''
t0 = time.time()
r = subprocess.run([sys.executable, "-m", "evaluation.score", "--results", os.path.join(OUT_DIR, "results.jsonl"),
                    "--gt", GT_PATH, "--out", OUT_DIR], capture_output=True, text=True)
print(r.stdout[-3000:], r.stderr[-3000:])
# question answering eval (TL-2): qa_metrics.json + qa_report.md; failure here never stops the run
r = subprocess.run([sys.executable, "-m", "evaluation.qa_eval", "--results", os.path.join(OUT_DIR, "results.jsonl"),
                    "--gt", GT_PATH, "--out", OUT_DIR], capture_output=True, text=True)
print(r.stdout[-1500:], r.stderr[-1500:])
TIMINGS["score_s"] = time.time() - t0
from IPython.display import Markdown, display
if os.path.exists(os.path.join(OUT_DIR, "report.md")):
    display(Markdown(open(os.path.join(OUT_DIR, "report.md"), encoding="utf-8").read()))
'''

FREE = STEPS["free"] + '''
import gc
for _name in ("client", "backend"):
    if _name in globals():
        del globals()[_name]
gc.collect()
torch.cuda.empty_cache()
print("GPU memory allocated after cleanup: %.2f GB" % (torch.cuda.memory_allocated() / 1e9))
'''

REFVOICE = STEPS["refvoice"] + '''
# Sooktam-2 clones the voice of a short reference clip. Your own clip in REF_VOICE_DIR wins; otherwise we fetch ONE
# pinned clip per language (sha256-checked, ~15 MB total, resampled to 24 kHz) from openly licensed speech data
# whose speakers consented to speech synthesis use. Credits: README "Voice credits" + voice_credits.json in the zip.
REF_VOICES = {}
_allow_dl = AUTO_REF_VOICE and "PYTEST_CURRENT_TEST" not in os.environ  # never download inside the test suite
if _allow_dl:
    os.environ["PADHKE_REF_DOWNLOAD"] = "1"
os.environ.setdefault("PADHKE_REF_CACHE", os.path.join(WORK, "ref_voices"))
if RUN_TTS:
    from padhke_sunao import refvoice
    _credits = {}
    for _lang in LANGS:
        _user = os.path.join(REF_VOICE_DIR, f"ref_{_lang}.wav") if REF_VOICE_DIR else None
        if _user and os.path.exists(_user):
            REF_VOICES[_lang] = "own clip: " + _user
            print(_lang, "-> own clip", _user)
            continue
        _got = refvoice.ensure_reference(_lang, allow_download=_allow_dl)
        REF_VOICES[_lang] = _got[0] if _got else None
        if _got:
            print(_lang, "->", _got[0], "| transcript:", _got[1])
            _meta = os.path.splitext(_got[0])[0] + ".json"
            if os.path.exists(_meta):
                _credits[_lang] = json.load(open(_meta, encoding="utf-8"))
        else:
            print(_lang, "-> NO reference voice; audio for this language will be skipped")
    if _credits:
        with open(os.path.join(OUT_DIR, "voice_credits.json"), "w", encoding="utf-8") as _f:
            json.dump(_credits, _f, ensure_ascii=False, indent=1)
'''

TTSENV = STEPS["ttsenv"] + '''
# Patram is unloaded (step e2). Build a venv that REUSES Kaggle's torch (--system-site-packages) and holds
# Sooktam-2's own pins (requirements-tts.txt: transformers==4.41.2, Indic text parsers, ...). Patram's stack in
# this kernel is untouched. Any failure here only means: no audio, text summaries still ship.
import subprocess, shutil
t0 = time.time()
TTS_READY, TTS_PY, SOOKTAM_SRC = False, None, None

def _sh(cmd, timeout=1800):
    print("$", " ".join(cmd)[:300], flush=True)
    p = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, bufsize=1)
    for line in p.stdout:
        if not line.startswith(("Requirement already satisfied", "  Using cached", "  Downloading")):
            print("   ", line.rstrip()[:300], flush=True)
    return p.wait(timeout=timeout)

if RUN_TTS:
    try:
        if TTS_PYTHON:
            TTS_PY = TTS_PYTHON
        elif "PYTEST_CURRENT_TEST" in os.environ:
            raise RuntimeError("inside the test suite: no venv/pip/network (set TTS_PYTHON to test the worker)")
        else:
            _venv = TTS_VENV_DIR or os.path.join(WORK, "ttsenv")
            if not os.path.exists(os.path.join(_venv, "bin", "python")):
                if _sh([sys.executable, "-m", "venv", "--system-site-packages", _venv]) != 0:
                    raise RuntimeError("venv creation failed")
            TTS_PY = os.path.join(_venv, "bin", "python")
            if _sh([TTS_PY, "-m", "pip", "install", "-q", "-r", os.path.join(REPO_DIR, "requirements-tts.txt")]) != 0:
                raise RuntimeError("pip install -r requirements-tts.txt failed (see log above)")
            if TTS_PIN_TORCH and _sh([TTS_PY, "-m", "pip", "install", "-q", "torch==2.6.0", "torchaudio==2.6.0"]) != 0:
                raise RuntimeError("pinning torch 2.6.0 in the venv failed")
            # Sooktam-2's f5_tts code is not on PyPI: fetch only the repo's code (not the 6.7 GB weights, which
            # AutoModel downloads itself) and put src/ on the worker's PYTHONPATH.
            from huggingface_hub import snapshot_download
            SOOKTAM_REVISION = "__SOOKTAM_REVISION__"  # = padhke_sunao.tts.SOOKTAM_REVISION; the worker executes this code
            _repo = snapshot_download("bharatgenai/sooktam2", revision=SOOKTAM_REVISION, token=os.environ.get("HF_TOKEN"),
                                      allow_patterns=["src/**", "*.py", "*.toml", "*.txt", "*.json", "*.sh", "LICENSE", "NOTICE"],
                                      local_dir=os.path.join(os.path.dirname(_venv), "sooktam2_code"))
            SOOKTAM_SRC = os.path.join(_repo, "src")
        _env = dict(os.environ, PYTHONPATH=os.pathsep.join(p for p in (REPO_DIR, SOOKTAM_SRC) if p))
        _code = "import app.tts_worker; print('worker importable')"
        if not TTS_PYTHON:  # the venv we built: check Sooktam-2's whole stack imports before spending time on it
            _code = ("import app.tts_worker, transformers, torch, torchaudio, f5_tts.api; print('venv OK: transformers',"
                     " transformers.__version__, '| torch', torch.__version__, '| cuda', torch.cuda.is_available())")
        _chk = subprocess.run([TTS_PY, "-c", _code],
                              env=_env, capture_output=True, text=True, timeout=600)
        print(_chk.stdout.strip(), _chk.stderr.strip()[-2000:])
        if _chk.returncode != 0:
            raise RuntimeError("TTS venv import check failed (see above). Try TTS_PIN_TORCH = True and re-run f1.")
        TTS_READY = True
    except Exception as e:
        print("!! TTS environment not available -> text-only demo. Reason:", e)
TIMINGS["tts_env_s"] = time.time() - t0
print("TTS ready:", TTS_READY)
'''
# Pinned Sooktam-2 commit, read from padhke_sunao/tts.py (not imported: TTS code stays out of the Patram kernel).
import re as _re  # noqa: E402

TTSENV = TTSENV.replace("__SOOKTAM_REVISION__", _re.search(
    r'^SOOKTAM_REVISION = "([0-9a-f]{40})"', (REPO / "padhke_sunao" / "tts.py").read_text(encoding="utf-8"), _re.M).group(1))

TTS = STEPS["tts"] + '''
t0 = time.time()
from padhke_sunao.schema import DocResult
results = {d["doc_id"]: DocResult.from_dict(d) for d in batch.read_jsonl(os.path.join(OUT_DIR, "results.jsonl"))}
demo_ids = list(DEMO_DOC_IDS) if DEMO_DOC_IDS else batch.pick_demo_subset(GTS, results)
print("demo subset:", demo_ids)
tts = {"made": [], "skipped": ["TTS off or environment not ready"]}
if RUN_TTS and TTS_READY:
    _jobs, _no_text = batch.build_tts_jobs(demo_ids, OUT_DIR, langs=LANGS)
    _env = dict(os.environ, PYTHONPATH=os.pathsep.join(p for p in (REPO_DIR, SOOKTAM_SRC) if p))
    if REF_VOICE_DIR:  # own clips (step f0) -> tts.py reads these env vars at import time in the worker
        for _lang in LANGS:
            _p = os.path.join(REF_VOICE_DIR, f"ref_{_lang}.wav")
            if os.path.exists(_p):
                _env[f"PADHKE_REF_AUDIO_{_lang.upper()}"] = _p
    # f0 already set PADHKE_REF_CACHE / PADHKE_REF_DOWNLOAD in os.environ, so the worker finds the cached clips.
    tts = batch.run_tts_worker(TTS_PY, _jobs, os.path.join(WORK, "tts_work"), cwd=REPO_DIR, env=_env,
                               timeout_s=TTS_TIMEOUT_MIN * 60, synth_spec=TTS_SYNTH)
    tts["skipped"] = _no_text + tts["skipped"]
    shutil.copy(os.path.join(WORK, "tts_work", "tts_report.json"), OUT_DIR) if os.path.exists(
        os.path.join(WORK, "tts_work", "tts_report.json")) else None
print("audio made:", len(tts["made"]), "| skipped:", len(tts["skipped"]))
for s in tts["skipped"]:
    print("  -", s)
if not tts["made"]:
    print("No audio: the demo app and static page will show the text summaries only.")
TIMINGS["tts_s"] = time.time() - t0
'''

ZIP = STEPS["zip"] + '''
batch.write_run_info(OUT_DIR, {
    "sample": False, "repo_url": REPO_URL, "commit": COMMIT, "model_id": MODEL_ID or "HFBackend default",
    "load_in_4bit": LOAD_IN_4BIT, "langs": list(LANGS), "today": str(TODAY_DATE), "demo_subset": demo_ids,
    "ref_voices": REF_VOICES,
    "gpu": [torch.cuda.get_device_name(i) for i in range(torch.cuda.device_count())],
    "timings_s": {k: round(v, 1) for k, v in TIMINGS.items()},
    "finished_at": time.strftime("%Y-%m-%d %H:%M:%S"),
})
names = batch.make_zip(OUT_DIR, ZIP_PATH)
print(f"{ZIP_PATH}: {len(names)} files, {os.path.getsize(ZIP_PATH)/1e6:.1f} MB")
for must in ("results.jsonl", "summaries.json", "metrics.json", "report.md", "per_field.csv", "run_info.json"):
    print(("  ok      " if must in names else "  MISSING ") + must)
'''

TIMING = STEPS["timing"] + '''
TIMINGS["total_s"] = time.time() - T_START
n = len(batch.done_ids(OUT_DIR))
print("=" * 44)
for k, v in TIMINGS.items():
    print(f"{k:>24}: {v:8.1f}" if isinstance(v, float) else f"{k:>24}: {v}")
if TIMINGS.get("docs_run_this_session"):
    print(f"{'sec per document':>24}: {TIMINGS['batch_s'] / TIMINGS['docs_run_this_session']:8.1f}")
print(f"{'documents in results':>24}: {n}")
print("=" * 44)
print("Download padhke_results.zip from the Output panel.")
'''


def install_cell() -> str:
    reqs = []
    for line in (REPO / "requirements-gpu.txt").read_text(encoding="utf-8").splitlines():
        line = line.split("#", 1)[0].strip()
        if line and not line.startswith("-"):
            reqs.append(line)
    quoted = " ".join(f'"{r}"' for r in reqs)
    return (
        STEPS["install"] + "\n"
        "# Built from requirements-gpu.txt by notebooks/build_notebook.py. torch is preinstalled on Kaggle.\n"
        f"!pip install -q {quoted}\n"
    )


def _md(src: str) -> dict:
    return {"cell_type": "markdown", "metadata": {}, "source": src.splitlines(keepends=True)}


def _code(src: str) -> dict:
    return {"cell_type": "code", "metadata": {}, "execution_count": None, "outputs": [],
            "source": src.strip("\n").splitlines(keepends=True)}


def build() -> dict:
    cells = [
        _md(INTRO),
        _code(CONFIG),
        _md("## a) Install dependencies"), _code(install_cell()),
        _md("## b) Clone the repository and load the test set"), _code(CLONE), _code(DATA),
        _md("## c) Load Patram 1.5 (once)"), _code(LOAD),
        _md("## c2) Smoke test: one clean document\nStops the notebook with clear instructions if the model output is "
            "broken, so the GPU budget is not spent on 40 bad documents. Set `SMOKE_TEST = False` to skip on re-runs."),
        _code(SMOKE),
        _md("## d) Read all test documents\nEach finished document is saved immediately. Re-running skips finished ones."),
        _code(BATCH), _code(FINALIZE),
        _md("## e) Score"), _code(SCORE),
        _md("## Free the GPU for speech synthesis"), _code(FREE),
        _md("## f0) Reference voices\nSooktam-2 needs a short reference clip + transcript per language. Uses your "
            "own clips if `REF_VOICE_DIR` is set, else pinned clips from open, consented speech data."),
        _code(REFVOICE),
        _md("## f1) Isolated speech environment\nSooktam-2 needs `transformers==4.41.2` and its own `f5_tts` code; "
            "Patram needs 4.57.6. So speech runs in a separate venv that reuses Kaggle's torch. If anything fails "
            "here the notebook continues with a text-only demo."), _code(TTSENV),
        _md("## f) Speak the demo subset with Sooktam-2"), _code(TTS),
        _md("## g) Package results"), _code(ZIP),
        _md("## h) Timing summary"), _code(TIMING),
    ]
    return {
        "cells": cells,
        "metadata": {
            "kernelspec": {"display_name": "Python 3", "language": "python", "name": "python3"},
            "language_info": {"name": "python"},
            "kaggle": {"accelerator": "nvidiaTeslaT4", "isInternetEnabled": True, "isGpuEnabled": True},
        },
        "nbformat": 4,
        "nbformat_minor": 5,
    }


def main() -> None:
    nb = build()
    for i, c in enumerate(nb["cells"]):
        c["id"] = f"cell-{i:02d}"
    OUT.write_text(json.dumps(nb, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"wrote {OUT} ({len(nb['cells'])} cells)")


if __name__ == "__main__":
    main()
