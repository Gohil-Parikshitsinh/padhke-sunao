"""Export a results folder as ONE self-contained HTML page: per document the Result and Show-to-someone phone
screens side by side (images base64, audio embedded if present). Fallback for the video; no server needed.

    python -m app.static_demo --results data/kaggle_results --out padhke_demo.html
    python -m app.static_demo --results data/kaggle_results --only ps_009 ps_001 --lang hi
"""
from __future__ import annotations

import argparse
import datetime
import html
from pathlib import Path
from typing import Optional

from app import docview, screens
from app.cache import Cache, load_cache
from app.render import CSS as OLD_CSS
from app.render import metrics_html, sample_banner, slices_html

PAGE_CSS = OLD_CSS + screens.CSS + """
body{margin:0;background:#E9E4DA}
.page{max-width:1000px;margin:0 auto;padding:20px 24px;font-family:Inter,system-ui,sans-serif}
h1{font-size:32px;margin:6px 0 4px} h2{font-size:24px;margin:22px 0 8px}
.doc{margin:26px 0;page-break-inside:avoid}
.pair{display:grid;grid-template-columns:1fr 1fr;gap:24px;align-items:start}
nav a{display:inline-block;margin:4px 10px 4px 0;font-size:15px}
@media (max-width:860px){.pair{grid-template-columns:1fr}}
"""


def render_page(cache: Cache, only: Optional[list[str]] = None, lang: str = "gu",
                today: Optional[datetime.date] = None, embed_audio: bool = True) -> str:
    today = docview.cache_today(cache, today)  # run_info.json first, then the given fallback
    docs = [d for d in cache.docs if not only or d.doc_id in only]
    e = html.escape
    nav, blocks = [], []
    for d in docs:
        v = docview.build(d, lang, today)
        if not embed_audio:
            v.audio = None
        tag = f" · {v.urgency_label}" if v.urgency_level in ("urgent", "soon") else ""
        unc = f" · {len(v.unclear)} unclear" if v.unclear else ""
        title = f"{d.doc_id} · {docview.doc_name(v.doc_type, 'en')}{tag}{unc}"
        nav.append(f'<a href="#{e(d.doc_id)}">{e(title)}</a>')
        blocks.append(
            f'<section class="doc" id="{e(d.doc_id)}"><h2>{e(title)}</h2><div class="pair">'
            f'{screens.result_screen(v, with_actions=True, show_href="#show-" + d.doc_id, chat_href="#" + d.doc_id)}'
            f'<div id="show-{e(d.doc_id)}">{screens.show_screen(v, done_href="#" + d.doc_id)}</div></div></section>'
        )
    return (
        "<!doctype html><html><head><meta charset='utf-8'>"
        "<meta name='viewport' content='width=device-width,initial-scale=1'>"
        f"<title>Padhke Sunao - demo</title>{screens.FONTS_LINK}<style>{PAGE_CSS}</style></head>"
        f"<body><div class='page'><h1>Padhke Sunao</h1>"
        f"<p>Photograph an official paper; Patram 1.5 reads it; we say what it is, who sent it, the amount, "
        f"the last date and what to do. Anything doubtful is marked UNCLEAR and never guessed. "
        f"Urgency counted from {e(today.isoformat())}.</p>"
        f"{sample_banner(cache)}<h2>Evaluation</h2>{slices_html(cache)}{metrics_html(cache)}"
        f"<h2>Documents</h2><nav>{''.join(nav)}</nav>{''.join(blocks)}</div></body></html>"
    )


def export(results_dir: str, out_path: str, only: Optional[list[str]] = None, embed_audio: bool = True,
           lang: str = "gu", today: Optional[datetime.date] = None) -> str:
    cache = load_cache(results_dir)
    Path(out_path).write_text(render_page(cache, only, lang, today, embed_audio), encoding="utf-8")
    return out_path


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--results", default="data/kaggle_results")
    ap.add_argument("--out", default="padhke_demo.html")
    ap.add_argument("--only", nargs="*", default=None, help="doc_ids to include (default: all)")
    ap.add_argument("--lang", default="gu", choices=docview.LANGS)
    ap.add_argument("--today", default=None, help="YYYY-MM-DD if run_info.json has no date")
    ap.add_argument("--no-audio", action="store_true", help="do not embed audio (smaller file)")
    args = ap.parse_args(argv)
    today = None
    if args.today:
        today = datetime.date.fromisoformat(args.today)
    out = export(args.results, args.out, args.only, not args.no_audio, args.lang, today)
    print(f"wrote {out} ({Path(out).stat().st_size / 1e6:.1f} MB)")


if __name__ == "__main__":
    main()
