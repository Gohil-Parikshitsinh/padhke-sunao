"""Run Sooktam-2 TTS jobs in a SEPARATE Python environment (the Kaggle notebook's isolated venv).

Why: Sooktam-2 needs its own f5_tts code plus transformers==4.41.2, while Patram 1.5 needs transformers 4.57.6.
So the notebook runs this script with the venv's python after Patram is unloaded:

    <venv>/bin/python -m app.tts_worker --jobs jobs.json --report tts_report.json

jobs.json:   [{"text": "...", "lang": "gu", "out_path": "/abs/audio/ps_001_gu.wav"}, ...]
report.json: {"ok": n, "failed": n, "jobs": [{"out_path", "lang", "ok", "error", "seconds"}], "done": bool}

The report is rewritten after EVERY job, so a timeout or crash still leaves a usable partial report.
Each job calls `padhke_sunao.tts.synthesize(text, lang, out_path)` (or the function given by --synth), which
returns the path or None and never raises; anything that does raise is caught here too. Exit code 0 unless the
jobs file itself cannot be read (2).
"""
from __future__ import annotations

import argparse
import importlib
import json
import logging
import os
import sys
import time
from pathlib import Path
from typing import Callable, Optional

DEFAULT_SYNTH = "padhke_sunao.tts:synthesize"


class _LastError(logging.Handler):
    """Keeps the last ERROR log line, so a None from synthesize() comes with its reason in the report."""

    def __init__(self):
        super().__init__(logging.ERROR)
        self.last: Optional[str] = None

    def emit(self, record):
        self.last = record.getMessage()[:500]


def load_synth(spec: str) -> Callable[[str, str, str], Optional[str]]:
    mod, _, fn = spec.partition(":")
    return getattr(importlib.import_module(mod), fn or "synthesize")


def _write(report_path: Path, report: dict) -> None:
    tmp = report_path.with_suffix(report_path.suffix + ".tmp")
    tmp.write_text(json.dumps(report, indent=1, ensure_ascii=False), encoding="utf-8")
    os.replace(tmp, report_path)


def run_jobs(jobs: list[dict], synth: Callable, report_path: str | os.PathLike, log=print) -> dict:
    report_path = Path(report_path)
    catcher = _LastError()
    logging.getLogger().addHandler(catcher)
    report = {"ok": 0, "failed": 0, "jobs": [], "done": False}
    _write(report_path, report)
    try:
        for i, job in enumerate(jobs, 1):
            out_path, lang = job.get("out_path", ""), job.get("lang", "")
            catcher.last = None
            t0 = time.time()
            error = None
            try:
                got = synth(job.get("text", ""), lang, out_path)
            except Exception as e:  # noqa: BLE001 - one bad clip must not stop the others
                got, error = None, f"{type(e).__name__}: {e}"[:500]
            ok = bool(got) and Path(got).is_file() and Path(got).stat().st_size > 44
            if not ok and error is None:
                error = catcher.last or ("synthesize returned None" if not got else "no audio file written")
            entry = {"out_path": out_path, "lang": lang, "ok": ok, "error": None if ok else error,
                     "seconds": round(time.time() - t0, 2)}
            report["jobs"].append(entry)
            report["ok" if ok else "failed"] += 1
            _write(report_path, report)
            log(f"[tts {i}/{len(jobs)}] {'OK  ' if ok else 'FAIL'} {Path(out_path).name} "
                f"({entry['seconds']}s){'' if ok else ' - ' + str(error)}", flush=True)
    finally:
        logging.getLogger().removeHandler(catcher)
    report["done"] = True
    _write(report_path, report)
    return report


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--jobs", required=True)
    ap.add_argument("--report", required=True)
    ap.add_argument("--synth", default=DEFAULT_SYNTH, help="module:function with synthesize()'s signature")
    args = ap.parse_args(argv)
    logging.basicConfig(level=logging.INFO, stream=sys.stdout, format="%(levelname)s %(name)s: %(message)s")
    try:
        jobs = json.loads(Path(args.jobs).read_text(encoding="utf-8"))
        assert isinstance(jobs, list)
    except Exception as e:  # noqa: BLE001
        print(f"cannot read jobs file {args.jobs}: {e}", file=sys.stderr)
        return 2
    try:
        synth = load_synth(args.synth)
    except Exception as e:  # noqa: BLE001 - e.g. a dependency missing in the venv: report every job as failed
        msg = f"cannot import {args.synth}: {type(e).__name__}: {e}"
        print(msg, flush=True)

        def synth(text, lang, out_path, _msg=msg):
            raise RuntimeError(_msg)

    print(f"tts worker: python {sys.version.split()[0]}, {len(jobs)} jobs", flush=True)
    try:
        import transformers

        print("tts worker: transformers", transformers.__version__, flush=True)
    except Exception:  # noqa: BLE001
        pass
    r = run_jobs(jobs, synth, args.report)
    print(f"tts worker: {r['ok']} ok, {r['failed']} failed", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
