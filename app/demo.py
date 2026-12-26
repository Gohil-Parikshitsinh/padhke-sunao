"""Padhke Sunao demo app: the three approved phone screens (Result, Show to someone, Chat) over cached results.

Replay mode (default, no GPU): shows cached Kaggle results.
    python -m app.demo --results data/kaggle_results
    python -m app.demo --results data/kaggle_results_sample     # SAMPLE cache shipped in the repo

Agent access (MCP server, streamable HTTP at http://127.0.0.1:7860/gradio_api/mcp/):
    python -m app.demo --results data/kaggle_results --mcp

Live mode (needs a CUDA GPU + requirements-gpu.txt): also lets you upload a photo and runs Patram on it.
    python -m app.demo --results data/kaggle_results --live
"""
import argparse
import datetime
import inspect
import sys
import tempfile
from pathlib import Path

from app import docview, mcp_tools, screens
from app.cache import Cache, DemoDoc, load_cache
from app.render import CSS as OLD_CSS
from app.render import metrics_html, sample_banner, slices_html

TITLE = "Padhke Sunao - read it, say it, never guess"
MAX_UPLOAD = "20mb"
LANG_CHOICES = [("ગુજરાતી", "gu"), ("हिन्दी", "hi"), ("English", "en")]
APP_CSS = screens.CSS + OLD_CSS + """
.ps-col{max-width:440px;margin:0 auto}
.ps-gbtn button,.ps-gbtn{min-height:56px!important;border-radius:16px!important;font-size:17px!important;font-weight:700!important}
.ps-gbtn-dark{background:#1C1B19!important;color:#fff!important}
.ps-gbtn-light{background:#EDE7DB!important;color:#1C1B19!important}
.ps-quick button,.ps-quick{min-height:44px!important;border-radius:999px!important;border:1.5px solid #1F6F54!important;
  background:#fff!important;color:#1F6F54!important;font-size:15px!important;font-weight:600!important}
.ps-ask textarea{font-size:16px!important;min-height:44px}
"""


def _make_live_runner(model_id, load_in_4bit: bool):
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
        po = run_document(image_path, state["client"], langs=("gu", "hi", "en"), doc_id="live")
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


def doc_choices(cache: Cache, today) -> list:
    out = []
    for d in cache.docs:
        v = docview.build(d, "en", today)
        tag = f" · {v.urgency_label}" if v.urgency_level in ("urgent", "soon") else ""
        unc = f" · {len(v.unclear)} unclear" if v.unclear else ""
        out.append((f"{d.doc_id} · {v.doc_name}{tag}{unc}", d.doc_id))
    return out


def build_ui(cache: Cache, live_runner=None, today=None, n_quick: int = 4):
    import gradio as gr

    today = today or docview.cache_today(cache)
    blocks_kw = {"title": TITLE}
    if "css" in inspect.signature(gr.Blocks.__init__).parameters:
        blocks_kw["css"] = APP_CSS  # gradio 4/5; gradio 6 takes css in launch()
    first = cache.docs[0].doc_id if cache.docs else None

    def views(doc_id, lang, history):
        v = docview.build(cache.by_id(doc_id), lang, today)
        quick = []
        try:
            from padhke_sunao.qa import suggested_questions

            quick = list(suggested_questions(cache.by_id(doc_id).result, lang))[:n_quick]
        except ImportError:
            pass
        btns = [gr.update(value=quick[i], visible=True) if i < len(quick) else gr.update(visible=False)
                for i in range(n_quick)]
        return [screens.result_screen(v, with_actions=False), screens.show_screen(v), screens.chat_screen(v, history)] + btns

    def on_doc(doc_id, lang):
        v = docview.build(cache.by_id(doc_id), lang, today)
        history = screens.chat_start(v)
        return [history] + views(doc_id, lang, history)

    def on_ask(question, doc_id, lang, history):
        question = (question or "").strip()
        if not question:
            return [history, ""] + views(doc_id, lang, history)
        from padhke_sunao.qa import answer_question

        doc = cache.by_id(doc_id)
        v = docview.build(doc, lang, today)
        ans = answer_question(doc.result, question, lang, today=today)
        history = history + [{"role": "user", "text": question}, screens.answer_message(v, ans)]
        return [history, ""] + views(doc_id, lang, history)

    def show(which):
        return [gr.update(visible=which == k) for k in ("result", "show", "chat")]

    with gr.Blocks(**blocks_kw) as ui:
        gr.HTML(f"{screens.FONTS_LINK}<style>{APP_CSS}</style>")  # works on every gradio version
        gr.Markdown(f"# {TITLE}")
        gr.HTML(sample_banner(cache))
        history = gr.State([])
        with gr.Tab("Phone"):
            with gr.Row():
                with gr.Column(scale=2, min_width=280):
                    doc_dd = gr.Dropdown(choices=doc_choices(cache, today), value=first, label="Document",
                                         interactive=True)
                    lang_rb = gr.Radio(choices=LANG_CHOICES, value="gu", label="Language / ભાષા / भाषा")
                    gr.Markdown(f"Urgency is counted from **{today.isoformat()}** (the day these results were read).")
                with gr.Column(scale=3, min_width=380, elem_classes=["ps-col"]):
                    with gr.Column(visible=True) as col_result:
                        result_html = gr.HTML()
                        with gr.Row():
                            btn_show = gr.Button("Show someone", elem_classes=["ps-gbtn", "ps-gbtn-dark"])
                            btn_chat = gr.Button("Ask a question", elem_classes=["ps-gbtn", "ps-gbtn-light"])
                    with gr.Column(visible=False) as col_show:
                        show_html = gr.HTML()
                        btn_done = gr.Button("Done", elem_classes=["ps-gbtn", "ps-gbtn-light"])
                    with gr.Column(visible=False) as col_chat:
                        chat_html = gr.HTML()
                        with gr.Row():
                            quick = [gr.Button("", visible=False, elem_classes=["ps-quick"]) for _ in range(n_quick)]
                        with gr.Row():
                            ask_box = gr.Textbox(placeholder="Ask anything…", show_label=False, scale=5,
                                                 elem_classes=["ps-ask"], lines=1)
                            send = gr.Button("Send", scale=1, elem_classes=["ps-gbtn", "ps-gbtn-dark"])
                            gr.Button("Voice: soon", scale=1, interactive=False, elem_id="ps-mic",
                                      elem_classes=["ps-gbtn"])
                        gr.HTML('<div class="ps-docmeta" style="text-align:center" title="coming soon">'
                                'Voice questions: coming soon</div>')
                        btn_back = gr.Button("Back to the result", elem_classes=["ps-gbtn", "ps-gbtn-light"])
            outs = [result_html, show_html, chat_html] + quick
            for comp in (doc_dd, lang_rb):
                comp.change(on_doc, [doc_dd, lang_rb], [history] + outs, api_name=False)
            ui.load(on_doc, [doc_dd, lang_rb], [history] + outs, api_name=False)
            cols = [col_result, col_show, col_chat]
            btn_show.click(lambda: show("show"), None, cols, api_name=False)
            btn_chat.click(lambda: show("chat"), None, cols, api_name=False)
            btn_done.click(lambda: show("result"), None, cols, api_name=False)
            btn_back.click(lambda: show("result"), None, cols, api_name=False)
            for b in quick:
                b.click(on_ask, [b, doc_dd, lang_rb, history], [history, ask_box] + outs, api_name=False)
            send.click(on_ask, [ask_box, doc_dd, lang_rb, history], [history, ask_box] + outs, api_name=False)
            ask_box.submit(on_ask, [ask_box, doc_dd, lang_rb, history], [history, ask_box] + outs, api_name=False)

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
                    with gr.Column(elem_classes=["ps-col"]):
                        live_lang = gr.Radio(choices=LANG_CHOICES, value="gu", label="Language")
                        btn = gr.Button("Read it to me", variant="primary")
                        live_result = gr.HTML()
                        live_show = gr.HTML()

                def on_live(path, lang):
                    if not path:
                        return "<b>Please add a photo.</b>", ""
                    v = docview.build(live_runner(path), lang, datetime.date.today())
                    return screens.result_screen(v, with_actions=False), screens.show_screen(v)

                btn.click(on_live, [inp, live_lang], [live_result, live_show], api_name=False)

        # Agent tools: exposed over the API, and as MCP tools when launched with mcp_server=True.
        for fn in mcp_tools.TOOLS:
            gr.api(fn, api_name=fn.__name__)
    return ui


def media_dirs(cache: Cache) -> list[str]:
    """Folders Gradio may serve: only those holding the documents' images/audio, never the whole repository
    (Gradio serves ANY file under allowed_paths to anyone who can reach the server, e.g. via --share)."""
    return sorted({str(Path(p).resolve().parent) for d in cache.docs for p in (d.image, *d.audio.values()) if p})


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--results", default="data/kaggle_results", help="unzipped padhke_results.zip folder")
    ap.add_argument("--live", action="store_true", help="enable the live tab (needs a CUDA GPU)")
    ap.add_argument("--mcp", action="store_true", help="also serve the agent tools as an MCP server")
    ap.add_argument("--today", default=None, help="YYYY-MM-DD for urgency if run_info.json has no date")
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
    fallback = datetime.date.fromisoformat(args.today) if args.today else None
    today = docview.cache_today(cache, fallback)
    print(f"[demo] loaded {len(cache.docs)} documents from {cache.root}, urgency counted from {today}"
          + (" (SAMPLE - not Patram)" if cache.is_sample else ""))

    live_runner = None
    if args.live:
        try:
            import torch  # noqa: F401

            if not torch.cuda.is_available():
                raise RuntimeError("no CUDA GPU")
            live_runner = _make_live_runner(args.model_id, not args.no_4bit)
        except Exception as e:  # noqa: BLE001
            print(f"[demo] --live disabled: {e}. Replay mode only.", file=sys.stderr)

    mcp_tools.configure(cache, today, live_runner)
    ui = build_ui(cache, live_runner, today)
    launch_kw = {"server_port": args.port, "share": args.share, "allowed_paths": media_dirs(cache)}
    import gradio as gr

    params = inspect.signature(gr.Blocks.launch).parameters
    if "css" in params:
        launch_kw["css"] = APP_CSS
    if args.mcp:
        if "mcp_server" not in params:
            print("[demo] this gradio has no MCP support: pip install 'gradio[mcp]>=5.28'", file=sys.stderr)
        else:
            launch_kw["mcp_server"] = True
            print(f"[demo] MCP server: http://127.0.0.1:{args.port}/gradio_api/mcp/  (tools: "
                  + ", ".join(f.__name__ for f in mcp_tools.TOOLS) + ")")
    if "max_file_size" in params:  # gradio's default is unlimited: cap uploads (a phone photo is a few MB)
        launch_kw["max_file_size"] = MAX_UPLOAD
    ui.launch(**launch_kw)


if __name__ == "__main__":
    main()
