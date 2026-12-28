"""Hugging Face Space (ZeroGPU): Padhke Sunao, live.

Tab 1 runs Patram 1.5 on any photo a visitor uploads (GPU per request via @spaces.GPU).
Tab 2 replays the 40-paper evaluation run (real saved Patram outputs) with the chat and show-to-someone screens.
Agent access: MCP server at /gradio_api/mcp/.

Needs a Space secret HF_TOKEN (read access; Patram 1.5 is a gated model).
Without a GPU (local test), set PADHKE_NO_MODEL=1 to use a fake model.
"""
import datetime
import os
import sys
from pathlib import Path

os.environ.setdefault("GRADIO_SERVER_NAME", "0.0.0.0")

import gradio as gr

try:
    import spaces  # Hugging Face ZeroGPU
except ImportError:  # local run: the decorator becomes a no-op
    class spaces:  # noqa: N801
        @staticmethod
        def GPU(*a, **k):
            return (lambda f: f) if not (a and callable(a[0])) else a[0]

from app import docview, mcp_tools, screens
from app.cache import DemoDoc, load_cache
from app.demo import APP_CSS, LANG_CHOICES, MAX_UPLOAD, build_ui, media_dirs
from padhke_sunao.patram_client import MockBackend, PatramClient
from padhke_sunao.pipeline import run_document

# --- model: loaded once at module level, on "cuda" (ZeroGPU emulates CUDA outside @spaces.GPU) ---
if os.environ.get("PADHKE_NO_MODEL"):
    CLIENT = PatramClient(MockBackend(default='{"doc_type":{"value":"electricity_bill","status":"read"}}'))
else:
    from padhke_sunao.patram_client import HFBackend

    CLIENT = PatramClient(HFBackend(load_in_4bit=False, dtype="bfloat16", device_map=None))


@spaces.GPU(duration=120)
def read_on_gpu(image_path: str):
    return run_document(image_path, CLIENT, langs=("gu", "hi", "en"), doc_id="live",
                        today=datetime.date.today())


def live_runner(image_path: str) -> DemoDoc:
    po = read_on_gpu(image_path)
    return DemoDoc("live", po.result, dict(po.summaries), {}, image_path)


CACHE = load_cache(Path("data/kaggle_results"))
TODAY = docview.cache_today(CACHE, None)
mcp_tools.configure(CACHE, TODAY, live_runner)

with gr.Blocks(title="Padhke Sunao: reads it, never guesses") as demo:
    gr.Markdown(
        "# Padhke Sunao\n"
        "Take a photo of an official paper (bill, bank letter, scheme notice, legal notice). "
        "**Patram 1.5** reads it and the app explains it in Gujarati, Hindi or English. "
        "Anything it isn't sure of is marked **unclear**, never guessed.\n\n"
        "Please upload only sample or public documents, never real personal papers."
    )
    with gr.Tab("📄 Try your own document"):
        with gr.Row():
            inp = gr.Image(label="Photo of the paper", type="filepath", height=520,
                           sources=["upload", "webcam", "clipboard"])
            with gr.Column(elem_classes=["ps-col"]):
                lang = gr.Radio(choices=LANG_CHOICES, value="gu", label="Language")
                btn = gr.Button("Read it to me", variant="primary")
                gr.Markdown("Takes about 20–60 seconds on a shared GPU.")
                out_result = gr.HTML()
                out_show = gr.HTML()

        def on_read(path, lang_code):
            if not path:
                return "<b>Please add a photo first.</b>", ""
            try:
                v = docview.build(live_runner(path), lang_code, datetime.date.today())
            except Exception as e:  # noqa: BLE001 - show a clear message instead of a stack trace
                print(f"[live] failed: {type(e).__name__}: {e}", file=sys.stderr)
                return ("<b>Sorry, this photo couldn't be read right now (GPU busy or daily limit reached). "
                        "Please try again in a minute.</b>"), ""
            return screens.result_screen(v, with_actions=False), screens.show_screen(v)

        btn.click(on_read, [inp, lang], [out_result, out_show], api_name=False)

    with gr.Tab("🧪 40 test papers (evaluation run)"):
        build_ui(CACHE, None, TODAY).render()

demo.queue(default_concurrency_limit=2)
demo.launch(css=APP_CSS, mcp_server=True, max_file_size=MAX_UPLOAD, allowed_paths=media_dirs(CACHE))
