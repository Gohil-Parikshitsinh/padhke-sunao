"""Export a results folder as ONE self-contained HTML page (images base64, audio embedded if present).

Fallback for the video recording: open the file in any browser, no Python server needed.
    python -m app.static_demo --results data/kaggle_results --out padhke_demo.html
    python -m app.static_demo --results data/kaggle_results --only <doc_id> <doc_id> ...
"""
from __future__ import annotations

import argparse
import base64
import html
import mimetypes
from pathlib import Path
from typing import Optional

from app.cache import LANG_NAMES, Cache, load_cache
from app.render import CSS, fields_html, metrics_html, sample_banner, slices_html, summary_html

PAGE_CSS = CSS + """
body{margin:0;background:#fafafa}
.page{max-width:1280px;margin:0 auto;padding:20px 28px}
h1{font-size:34px;margin:6px 0 4px} h2{font-size:26px;margin:18px 0 8px}
.doc{background:#fff;border:1px solid #ddd;border-radius:14px;padding:18px 22px;margin:22px 0;page-break-inside:avoid}
.grid{display:grid;grid-template-columns:5fr 6fr;gap:22px}
.grid img{width:100%;border:1px solid #ccc;border-radius:8px}
.langs{display:grid;grid-template-columns:1fr 1fr;gap:22px}
audio{width:100%;margin-top:6px}
nav a{display:inline-block;margin:4px 10px 4px 0;font-size:17px}
@media (max-width:900px){.grid,.langs{grid-template-columns:1fr}}
"""


def _data_uri(path: Optional[str]) -> Optional[str]:
    if not path or not Path(path).exists():
        return None
    mime = mimetypes.guess_type(path)[0] or "application/octet-stream"
    b64 = base64.b64encode(Path(path).read_bytes()).decode("ascii")
    return f"data:{mime};base64,{b64}"


def render_page(cache: Cache, only: Optional[list[str]] = None, embed_audio: bool = True) -> str:
    docs = [d for d in cache.docs if not only or d.doc_id in only]
    e = html.escape
    nav = " ".join(f'<a href="#{e(d.doc_id)}">{e(d.title)}</a>' for d in docs)
    blocks = []
    for d in docs:
        img = _data_uri(d.image)
        img_html = f'<img alt="{e(d.doc_id)}" src="{img}">' if img else '<p class="ps-meta">(image not in cache)</p>'
        langs = []
        for lang in ("gu", "hi"):
            a = _data_uri(d.audio.get(lang)) if embed_audio else None
            audio = f'<audio controls preload="none" src="{a}"></audio>' if a else ""
            langs.append(f"<div><h3>{e(LANG_NAMES[lang])}</h3>{summary_html(d, lang)}{audio}</div>")
        blocks.append(
            f'<section class="doc" id="{e(d.doc_id)}"><h2>{e(d.title)}</h2>'
            f'<div class="grid"><div>{img_html}</div><div><h3>What Patram read</h3>{fields_html(d)}</div></div>'
            f'<div class="langs">{"".join(langs)}</div></section>'
        )
    return (
        "<!doctype html><html><head><meta charset='utf-8'>"
        "<meta name='viewport' content='width=device-width,initial-scale=1'>"
        f"<title>Padhke Sunao - demo</title><style>{PAGE_CSS}</style></head>"
        f"<body><div class='page ps-wrap'><h1>Padhke Sunao</h1>"
        f"<p>Photograph an official paper; Patram 1.5 reads it; we say what it is, who sent it, the amount, "
        f"the last date and what to do. Anything doubtful is marked UNCLEAR and never guessed.</p>"
        f"{sample_banner(cache)}<h2>Evaluation</h2>{slices_html(cache)}{metrics_html(cache)}<h2>Documents</h2><nav>{nav}</nav>"
        f"{''.join(blocks)}</div></body></html>"
    )


def export(results_dir: str, out_path: str, only: Optional[list[str]] = None, embed_audio: bool = True) -> str:
    cache = load_cache(results_dir)
    page = render_page(cache, only, embed_audio)
    Path(out_path).write_text(page, encoding="utf-8")
    return out_path


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--results", default="data/kaggle_results")
    ap.add_argument("--out", default="padhke_demo.html")
    ap.add_argument("--only", nargs="*", default=None, help="doc_ids to include (default: all)")
    ap.add_argument("--no-audio", action="store_true", help="do not embed audio (smaller file)")
    args = ap.parse_args(argv)
    out = export(args.results, args.out, args.only, not args.no_audio)
    size = Path(out).stat().st_size / 1e6
    print(f"wrote {out} ({size:.1f} MB)")


if __name__ == "__main__":
    main()
