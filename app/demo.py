"""Padhke Sunao demo app.

Replay mode (default, no GPU): shows cached Kaggle results.
    python -m app.demo --results data/kaggle_results
    python -m app.demo --results data/kaggle_results_sample     # SAMPLE cache shipped in the repo

Live mode (needs a CUDA GPU + requirements-gpu.txt): also lets you upload a photo and runs Patram on it.
    python -m app.demo --results data/kaggle_results --live
"""

import argparse
import inspect
import sys
import tempfile
from pathlib import Path

from app.cache import LANG_NAMES, Cache, DemoDoc, load_cache
from app.render import CSS, fields_html, metrics_html, sample_banner, slices_html, summary_html

TITLE = "Padhke Sunao - read it, say it, never guess"


def _doc_views(doc: DemoDoc):
    return (
        doc.image,
        f"### {doc.title}",
        fields_html(doc),
        summary_html(doc, "gu"),
        doc.audio.get("gu"),
        summary_html(doc, "hi"),
        doc.audio.get("hi"),
    )


def _make_live_runner(model_id: str | None, load_in_4bit: bool):
    """Lazily build a function image_path -> DemoDoc using the real model. Imports torch only here."""
    state: dict = {}

    def run(image_path: str) -> DemoDoc:
        from padhke_sunao.patram_client import HFBackend, PatramClient
        from padhke_sunao.pipeline import run_document

        if "client" not in state:
            kw = {"load_in_4bit": load_in_4bit}
            if model_id:
                kw["model_id"] = model_id
            state["client"] = PatramClient(HFBackend(**kw))
        po = run_document(image_path, state["client"], langs=("gu", "hi"), doc_id="live")
        audio = {}
        try:
            from padhke_sunao.tts import synthesize

            tmp = Path(tempfile.mkdtemp(prefix="ps_live_"))
            for lang in ("gu", "hi"):
                text = po.summaries.get(lang)
                if text:
                    got = synthesize(text, lang, str(tmp / f"live_{lang}.wav"))
                    if got:
                        audio[lang] = got
        except Exception as e:  # noqa: BLE001 - audio is optional
            print(f"[live] TTS skipped: {e}", file=sys.stderr)
        return DemoDoc("live", po.result, dict(po.summaries), audio, image_path)

    return run


def build_ui(cache: Cache, live_runner=None):
    import gradio as gr

    blocks_kw = {"title": TITLE}
    if "css" in inspect.signature(gr.Blocks.__init__).parameters:
        blocks_kw["css"] = CSS  # gradio 4/5; gradio 6 takes css in launch()

    docs = cache.docs
    gallery_items = [(d.image, d.title) for d in docs if d.image]
    gallery_docs = [d for d in docs if d.image]

    with gr.Blocks(**blocks_kw) as ui:
        gr.HTML(f'<style>{CSS}</style>')  # works on every gradio version
        gr.Markdown(f"# {TITLE}")
        gr.HTML(sample_banner(cache))
        with gr.Tab("Documents"):
            gallery = gr.Gallery(
                value=gallery_items, label="Pick a document", columns=6, height=230,
                allow_preview=False, object_fit="contain",
            )
            title = gr.Markdown()
            with gr.Row():
                with gr.Column(scale=5):
                    image = gr.Image(label="Photo of the paper", type="filepath", height=620, interactive=False)
                with gr.Column(scale=6):
                    gr.Markdown("## What Patram read")
                    fields = gr.HTML()
            with gr.Row():
                with gr.Column():
                    gr.Markdown(f"## {LANG_NAMES['gu']}")
                    sum_gu = gr.HTML()
                    audio_gu = gr.Audio(label="Listen (Gujarati)", type="filepath", interactive=False)
                with gr.Column():
                    gr.Markdown(f"## {LANG_NAMES['hi']}")
                    sum_hi = gr.HTML()
                    audio_hi = gr.Audio(label="Listen (Hindi)", type="filepath", interactive=False)
            outputs = [image, title, fields, sum_gu, audio_gu, sum_hi, audio_hi]

            def on_select(evt: gr.SelectData):
                return _doc_views(gallery_docs[evt.index])

            gallery.select(on_select, None, outputs)
            if gallery_docs:
                ui.load(lambda: _doc_views(gallery_docs[0]), None, outputs)

        with gr.Tab("Evaluation"):
            gr.HTML(sample_banner(cache))
            gr.Markdown("## Metrics on the synthetic test set")
            if slices_html(cache):
                gr.Markdown("### By image quality")
                gr.HTML(slices_html(cache))
                gr.Markdown("### All metrics")
            gr.HTML(metrics_html(cache))
            if cache.report_md:
                with gr.Accordion("Full report (report.md)", open=False):
                    gr.Markdown(cache.report_md)

        if live_runner is not None:
            with gr.Tab("Live (GPU)"):
                gr.Markdown("Upload a photo of a document. Patram 1.5 runs on this machine's GPU.")
                with gr.Row():
                    inp = gr.Image(label="Photo", type="filepath", height=520)
                    with gr.Column():
                        live_fields = gr.HTML()
                with gr.Row():
                    l_sum_gu, l_audio_gu = gr.HTML(), gr.Audio(type="filepath", interactive=False)
                    l_sum_hi, l_audio_hi = gr.HTML(), gr.Audio(type="filepath", interactive=False)
                btn = gr.Button("Read it to me", variant="primary")

                def on_live(path):
                    if not path:
                        return ("<b>Please add a photo.</b>", "", None, "", None)
                    d = live_runner(path)
                    return (fields_html(d), summary_html(d, "gu"), d.audio.get("gu"),
                            summary_html(d, "hi"), d.audio.get("hi"))

                btn.click(on_live, [inp], [live_fields, l_sum_gu, l_audio_gu, l_sum_hi, l_audio_hi])
    return ui


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--results", default="data/kaggle_results", help="unzipped padhke_results.zip folder")
    ap.add_argument("--live", action="store_true", help="enable the live tab (needs a CUDA GPU)")
    ap.add_argument("--model-id", default=None, help="override Patram model id for --live")
    ap.add_argument("--no-4bit", action="store_true", help="load Patram in bf16/fp16 instead of 4-bit (--live)")
    ap.add_argument("--port", type=int, default=7860)
    ap.add_argument("--share", action="store_true", help="create a public gradio link")
    args = ap.parse_args(argv)

    results = Path(args.results)
    if not (results / "results.jsonl").exists():
        sample = Path(__file__).resolve().parent.parent / "data" / "kaggle_results_sample"
        print(f"[demo] {results} has no results.jsonl - falling back to the SAMPLE cache {sample}", file=sys.stderr)
        results = sample
    cache = load_cache(results)
    print(f"[demo] loaded {len(cache.docs)} documents from {cache.root}"
          + (" (SAMPLE - mock model)" if cache.is_sample else ""))

    live_runner = None
    if args.live:
        try:
            import torch  # noqa: F401

            if not torch.cuda.is_available():
                raise RuntimeError("no CUDA GPU")
            live_runner = _make_live_runner(args.model_id, not args.no_4bit)
        except Exception as e:  # noqa: BLE001
            print(f"[demo] --live disabled: {e}. Replay mode only.", file=sys.stderr)

    ui = build_ui(cache, live_runner)
    launch_kw = {"server_port": args.port, "share": args.share, "allowed_paths": [str(cache.root.resolve()), str(Path(__file__).resolve().parent.parent)]}
    import gradio as gr

    if "css" in inspect.signature(gr.Blocks.launch).parameters:
        launch_kw["css"] = CSS
    ui.launch(**launch_kw)


if __name__ == "__main__":
    main()
