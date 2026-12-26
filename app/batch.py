"""Batch-run helpers used by notebooks/kaggle_batch_run.ipynb (and by app/build_sample.py).

The real model runs essentially ONCE on a free Kaggle GPU, so this logic lives in a tested module
instead of in notebook cells. Nothing here imports torch/transformers; the GPU work happens inside
the `run_fn` / `synth_fn` callables that the notebook passes in.

Results directory layout (this is also what `python -m app.demo --results <dir>` reads):

    results.jsonl        one DocResult.to_dict() per line (appended + fsynced per document)
    summaries.jsonl      {"doc_id", "summaries": {lang: text}} per line (append-only, resume-safe)
    summaries.json       {doc_id: {lang: text}} (built by finalize())
    errors.json          docs whose pipeline call raised, with the error text
    metrics.json, report.md, per_field.csv   written by `python -m evaluation.score`
    audio/<doc_id>_<lang>.wav               demo subset only
    images/<doc_id>.<ext>                   copies of the input images (so the cache is self-contained)
    ground_truth.jsonl   copy of the test-set ground truth (used to label degradations in the demo)
    run_info.json        model id, quantisation, GPU, timings, git commit, "sample" flag
"""
from __future__ import annotations

import json
import os
import shutil
import time
import zipfile
from pathlib import Path
from typing import Callable, Iterable, Optional

from padhke_sunao.schema import (
    FIELD_NAMES,
    DocResult,
    DocType,
    ExtractedField,
    FieldStatus,
    GroundTruth,
)

RESULTS = "results.jsonl"
SUMMARIES_JSONL = "summaries.jsonl"
SUMMARIES = "summaries.json"
ERRORS = "errors.json"
RUN_INFO = "run_info.json"
GT_COPY = "ground_truth.jsonl"
ZIP_MEMBERS_EVAL = ("metrics.json", "report.md", "per_field.csv")


# --------------------------------------------------------------------------- ground truth
def load_ground_truth(path: str | os.PathLike) -> list[GroundTruth]:
    out = []
    with open(path, encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            d = json.loads(line)
            out.append(
                GroundTruth(
                    doc_id=d["doc_id"],
                    values=d.get("values", {}),
                    unreadable=list(d.get("unreadable", []) or []),
                    degradation=d.get("degradation"),
                    image_path=d.get("image_path", ""),
                )
            )
    return out


def read_jsonl(path: str | os.PathLike) -> list[dict]:
    p = Path(path)
    if not p.exists():
        return []
    rows = []
    with open(p, encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            try:
                rows.append(json.loads(line))
            except json.JSONDecodeError:
                # A half-written last line (kernel killed mid-write). Ignore it; the doc is re-run.
                continue
    return rows


def done_ids(out_dir: str | os.PathLike) -> set[str]:
    return {r["doc_id"] for r in read_jsonl(Path(out_dir) / RESULTS) if "doc_id" in r}


def _append_line(path: Path, obj: dict) -> None:
    # If a previous write was cut off mid-line, start on a fresh line so this record stays parseable.
    if path.exists() and path.stat().st_size > 0:
        with open(path, "rb") as f:
            f.seek(-1, os.SEEK_END)
            needs_nl = f.read(1) != b"\n"
        if needs_nl:
            with open(path, "a", encoding="utf-8") as f:
                f.write("\n")
    with open(path, "a", encoding="utf-8") as f:
        f.write(json.dumps(obj, ensure_ascii=False) + "\n")
        f.flush()
        os.fsync(f.fileno())


# --------------------------------------------------------------------------- batch run
def run_batch(
    gts: list[GroundTruth],
    client,
    out_dir: str | os.PathLike,
    run_fn: Callable,
    repo_root: str | os.PathLike = ".",
    langs: tuple[str, ...] = ("gu", "hi"),
    today=None,
    progress: Optional[Callable[[Iterable], Iterable]] = None,
    on_error: Optional[Callable[[str, BaseException], None]] = None,
) -> dict:
    """Run `run_fn(image_path, client, langs=, today=, doc_id=)` over every doc not yet in results.jsonl.

    Each finished DocResult is appended and fsynced immediately, so a crash or a Kaggle timeout
    loses at most one document; re-running skips everything already done. Docs that raise are NOT
    written (so a re-run retries them); they are listed in errors.json.
    Returns {"ran": n, "skipped": n, "errors": {doc_id: msg}, "seconds": float}.
    """
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    root = Path(repo_root)
    already = done_ids(out)
    todo = [g for g in gts if g.doc_id not in already]
    errors: dict[str, str] = {}
    ran = 0
    t0 = time.time()
    it = progress(todo) if progress else todo
    for gt in it:
        img = str(root / gt.image_path)
        try:
            po = run_fn(img, client, langs=langs, today=today, doc_id=gt.doc_id)
        except Exception as e:  # noqa: BLE001 - one bad doc must not kill a once-only GPU run
            errors[gt.doc_id] = f"{type(e).__name__}: {e}"
            if on_error:
                on_error(gt.doc_id, e)
            continue
        result = po.result
        if result.doc_id != gt.doc_id:
            result.doc_id = gt.doc_id
        _append_line(out / RESULTS, result.to_dict())
        _append_line(out / SUMMARIES_JSONL, {"doc_id": gt.doc_id, "summaries": dict(po.summaries or {})})
        ran += 1
    (out / ERRORS).write_text(json.dumps(errors, indent=2, ensure_ascii=False), encoding="utf-8")
    return {"ran": ran, "skipped": len(gts) - len(todo), "errors": errors, "seconds": time.time() - t0}


def abstain_result(doc_id: str, reason: str) -> DocResult:
    """Every field UNCLEAR: what we report when the pipeline itself failed on a document."""
    return DocResult(
        doc_id,
        {n: ExtractedField(n, None, FieldStatus.UNCLEAR, reason) for n in FIELD_NAMES},
        raw_model_output=f"PIPELINE_ERROR: {reason}",
    )


def finalize(gts: list[GroundTruth], out_dir: str | os.PathLike, repo_root: str | os.PathLike = ".",
             copy_images: bool = True) -> dict:
    """Make the results dir complete and self-contained before scoring/zipping.

    - docs still missing (pipeline kept failing) get an all-UNCLEAR record, so the scorer sees all
      docs and a failure is counted as abstention, never as a silent value;
    - summaries.jsonl is folded into summaries.json;
    - input images and the ground truth are copied in, so the demo app needs nothing else.
    """
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    errors = {}
    if (out / ERRORS).exists():
        errors = json.loads((out / ERRORS).read_text(encoding="utf-8") or "{}")
    have = done_ids(out)
    filled = []
    for g in gts:
        if g.doc_id not in have:
            reason = "pipeline error: " + errors.get(g.doc_id, "not processed")
            _append_line(out / RESULTS, abstain_result(g.doc_id, reason).to_dict())
            filled.append(g.doc_id)

    summaries: dict[str, dict] = {}
    for row in read_jsonl(out / SUMMARIES_JSONL):
        summaries[row["doc_id"]] = row.get("summaries", {})
    (out / SUMMARIES).write_text(json.dumps(summaries, indent=2, ensure_ascii=False), encoding="utf-8")

    img_dir = out / "images"
    if copy_images:
        img_dir.mkdir(exist_ok=True)
    root = Path(repo_root)
    with open(out / GT_COPY, "w", encoding="utf-8") as f:
        for g in gts:
            src = root / g.image_path
            rel = g.image_path
            if copy_images and src.exists():
                dst = img_dir / f"{g.doc_id}{src.suffix.lower() or '.jpg'}"
                if src.resolve() != dst.resolve():
                    shutil.copyfile(src, dst)
                rel = f"images/{dst.name}"
            d = {
                "doc_id": g.doc_id,
                "values": g.values,
                "unreadable": g.unreadable,
                "degradation": g.degradation,
                "image_path": rel,  # relative to the RESULTS dir if copied, else to the repo root
            }
            f.write(json.dumps(d, ensure_ascii=False) + "\n")
    return {"filled_with_abstain": filled, "n_summaries": len(summaries)}


# --------------------------------------------------------------------------- demo subset
def _is_destructive(g: GroundTruth) -> bool:
    return bool(g.unreadable)


def pick_demo_subset(gts: list[GroundTruth], results: dict[str, DocResult] | None = None, n_destructive: int = 2) -> list[str]:
    """One clean document per doc type + `n_destructive` destroyed ones (prefer ones where we said 'unclear')."""
    results = results or {}

    def failed(g):  # pipeline crashed on it -> nothing to say, useless for the demo
        r = results.get(g.doc_id)
        return bool(r and (r.raw_model_output or "").startswith("PIPELINE_ERROR"))

    chosen: list[str] = []
    for dt in DocType:
        if dt is DocType.UNKNOWN:
            continue
        for g in gts:
            if g.values.get("doc_type") == dt.value and not g.degradation and not g.unreadable and not failed(g):
                chosen.append(g.doc_id)
                break
    destructive = [g for g in gts if _is_destructive(g) and not failed(g)]

    def n_unclear(g):
        r = results.get(g.doc_id)
        return -sum(1 for f in r.fields.values() if f.status is FieldStatus.UNCLEAR) if r else 0

    destructive.sort(key=n_unclear)
    # Prefer different doc types among the destructive examples.
    seen_types: set = set()
    picked = []
    for g in destructive:
        t = g.values.get("doc_type")
        if t not in seen_types:
            picked.append(g.doc_id)
            seen_types.add(t)
        if len(picked) >= n_destructive:
            break
    for g in destructive:
        if len(picked) >= n_destructive:
            break
        if g.doc_id not in picked:
            picked.append(g.doc_id)
    return chosen + [d for d in picked if d not in chosen]


# --------------------------------------------------------------------------- TTS
def synthesize_demo(
    doc_ids: list[str],
    out_dir: str | os.PathLike,
    synth_fn: Optional[Callable[[str, str, str], Optional[str]]],
    langs: tuple[str, ...] = ("gu", "hi"),
    log: Callable[[str], None] = print,
) -> dict:
    """Write audio/<doc_id>_<lang>.wav for the demo subset. Never raises: TTS failure = skipped clip."""
    out = Path(out_dir)
    summaries = {}
    if (out / SUMMARIES).exists():
        summaries = json.loads((out / SUMMARIES).read_text(encoding="utf-8"))
    else:
        for row in read_jsonl(out / SUMMARIES_JSONL):
            summaries[row["doc_id"]] = row.get("summaries", {})
    audio = out / "audio"
    audio.mkdir(parents=True, exist_ok=True)
    made, skipped = [], []
    for doc_id in doc_ids:
        for lang in langs:
            text = (summaries.get(doc_id) or {}).get(lang)
            target = audio / f"{doc_id}_{lang}.wav"
            if not text:
                skipped.append(f"{doc_id}_{lang}: no summary text")
                continue
            if synth_fn is None:
                skipped.append(f"{doc_id}_{lang}: TTS unavailable")
                continue
            try:
                got = synth_fn(text, lang, str(target))
            except Exception as e:  # noqa: BLE001
                got = None
                log(f"TTS failed for {doc_id}/{lang}: {type(e).__name__}: {e}")
            if got and Path(got).exists():
                if Path(got).resolve() != target.resolve():
                    shutil.copyfile(got, target)
                made.append(target.name)
            else:
                skipped.append(f"{doc_id}_{lang}: synthesize returned None")
    return {"made": made, "skipped": skipped}


# --------------------------------------------------------------------------- packaging
def write_run_info(out_dir: str | os.PathLike, info: dict) -> None:
    p = Path(out_dir) / RUN_INFO
    old = json.loads(p.read_text(encoding="utf-8")) if p.exists() else {}
    old.update(info)
    p.write_text(json.dumps(old, indent=2, ensure_ascii=False), encoding="utf-8")


def make_zip(out_dir: str | os.PathLike, zip_path: str | os.PathLike) -> list[str]:
    """Zip the whole results dir (flat, relative paths) so it can be unzipped into data/kaggle_results/."""
    out = Path(out_dir)
    names = []
    with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as z:
        for p in sorted(out.rglob("*")):
            if p.is_file() and p.resolve() != Path(zip_path).resolve():
                arc = p.relative_to(out).as_posix()
                z.write(p, arc)
                names.append(arc)
    return names


# --------------------------------------------------------------------------- smoke test
def pick_smoke_doc(gts: list[GroundTruth]) -> GroundTruth:
    """First clean electricity bill (falls back to the first clean doc, then the first doc)."""
    clean = [g for g in gts if not g.degradation and not g.unreadable]
    for g in clean:
        if g.values.get("doc_type") == DocType.ELECTRICITY_BILL.value:
            return g
    return (clean or gts)[0]


def smoke_check(result: DocResult) -> list[str]:
    """Problems that mean the real model call is broken (empty list = looks fine). Run on ONE clean document."""
    raw = (result.raw_model_output or "").strip()
    problems = []
    if not raw:
        problems.append("raw model output is empty (or the model call raised)")
    elif "{" not in raw:
        problems.append("raw model output does not look like JSON (no '{')")
    fields = [result.get(n) for n in FIELD_NAMES]
    reasons = " ".join((f.reason or "") for f in fields)
    if "unparseable model output" in reasons:
        problems.append("the parser could not read the model output (unparseable)")
    if "model call failed" in reasons:
        problems.append("the model call itself failed: " + next(f.reason for f in fields if f.reason and "model call failed" in f.reason))
    if all(f.status is FieldStatus.UNCLEAR for f in fields):
        problems.append("every field is UNCLEAR on a CLEAN document")
    return problems


# --------------------------------------------------------------------------- TTS in an isolated environment
def build_tts_jobs(doc_ids: list[str], out_dir: str | os.PathLike, langs: tuple[str, ...] = ("gu", "hi")) -> tuple[list[dict], list[str]]:
    """Jobs for app.tts_worker: [{text, lang, out_path}] for every demo doc/lang that has summary text."""
    out = Path(out_dir)
    summaries = {}
    if (out / SUMMARIES).exists():
        summaries = json.loads((out / SUMMARIES).read_text(encoding="utf-8"))
    else:
        for row in read_jsonl(out / SUMMARIES_JSONL):
            summaries[row["doc_id"]] = row.get("summaries", {})
    (out / "audio").mkdir(parents=True, exist_ok=True)
    jobs, skipped = [], []
    for doc_id in doc_ids:
        for lang in langs:
            text = (summaries.get(doc_id) or {}).get(lang)
            if not text:
                skipped.append(f"{doc_id}_{lang}: no summary text")
                continue
            jobs.append({"text": text, "lang": lang, "out_path": str((out / "audio" / f"{doc_id}_{lang}.wav").resolve())})
    return jobs, skipped


def run_tts_worker(
    python: str,
    jobs: list[dict],
    work_dir: str | os.PathLike,
    cwd: str | os.PathLike,
    env: Optional[dict] = None,
    timeout_s: float = 2400,
    synth_spec: Optional[str] = None,
    log: Callable[[str], None] = print,
) -> dict:
    """Run app.tts_worker with another interpreter (the TTS venv), streaming its log; never raises.

    Returns {"made": [wav names], "skipped": [...], "returncode": int|None, "timed_out": bool}.
    """
    import subprocess

    work = Path(work_dir)
    work.mkdir(parents=True, exist_ok=True)
    jobs_path, report_path = work / "tts_jobs.json", work / "tts_report.json"
    jobs_path.write_text(json.dumps(jobs, ensure_ascii=False, indent=1), encoding="utf-8")
    if report_path.exists():
        report_path.unlink()
    cmd = [python, "-u", "-m", "app.tts_worker", "--jobs", str(jobs_path), "--report", str(report_path)]
    if synth_spec:
        cmd += ["--synth", synth_spec]
    rc, timed_out = None, False
    t0 = time.time()
    try:
        proc = subprocess.Popen(cmd, cwd=str(cwd), env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                text=True, bufsize=1)
        import threading

        def _pump():
            for line in proc.stdout:
                log(line.rstrip())

        th = threading.Thread(target=_pump, daemon=True)
        th.start()
        try:
            rc = proc.wait(timeout=timeout_s)
        except subprocess.TimeoutExpired:
            timed_out = True
            proc.kill()
            proc.wait()
            log(f"TTS worker killed after {timeout_s:.0f}s timeout; keeping the clips finished so far")
        th.join(timeout=5)
    except Exception as e:  # noqa: BLE001 - e.g. the venv python does not exist
        log(f"TTS worker could not run: {type(e).__name__}: {e}")
    report = {}
    if report_path.exists():
        try:
            report = json.loads(report_path.read_text(encoding="utf-8"))
        except ValueError:
            report = {}
    made, skipped = [], []
    by_path = {j["out_path"]: j for j in report.get("jobs", [])}
    for job in jobs:
        name = Path(job["out_path"]).name
        r = by_path.get(job["out_path"])
        p = Path(job["out_path"])
        if r and r.get("ok") and p.is_file() and p.stat().st_size > 44:
            made.append(name)
        else:
            skipped.append(f"{name[:-4]}: " + ((r or {}).get("error") or ("timeout" if timed_out else "not run")))
    return {"made": made, "skipped": skipped, "returncode": rc, "timed_out": timed_out,
            "seconds": round(time.time() - t0, 1)}
