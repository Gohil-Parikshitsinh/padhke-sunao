"""HTML rendering shared by the Gradio demo and the static export. Large text, simple layout (video-friendly)."""
from __future__ import annotations

import html

from app.cache import LANG_NAMES, Cache, DemoDoc

CSS = """
.ps-wrap{font-family:system-ui,-apple-system,'Segoe UI','Noto Sans','Noto Sans Gujarati','Noto Sans Devanagari',sans-serif;font-size:20px;line-height:1.45;color:#1b1b1b}
.ps-banner{background:#fff4d6;border:2px solid #e0a800;color:#6b4e00;padding:10px 14px;border-radius:10px;font-weight:700;margin:6px 0 12px}
.ps-field{display:flex;gap:14px;align-items:flex-start;padding:12px 14px;border-radius:12px;margin:8px 0;border:2px solid #e3e3e3;background:#fff}
.ps-field.read{border-color:#2e9d4f;background:#effaf2}
.ps-field.unclear{border-color:#e0a800;background:#fff8e6}
.ps-badge{flex:0 0 auto;font-weight:800;font-size:16px;padding:4px 12px;border-radius:999px;color:#fff;letter-spacing:.03em;min-width:92px;text-align:center}
.ps-badge.read{background:#2e7d32}
.ps-badge.unclear{background:#b26a00}
.ps-label{font-size:16px;color:#555;text-transform:uppercase;letter-spacing:.04em}
.ps-value{font-size:24px;font-weight:700}
.ps-reason{font-size:17px;color:#7a5200;margin-top:2px}
.ps-summary{font-size:24px;line-height:1.6;background:#f5f7fb;border-left:6px solid #3d5afe;padding:12px 16px;border-radius:8px;margin:8px 0}
.ps-meta{font-size:16px;color:#666}
.ps-metrics{border-collapse:collapse;font-size:19px}
.ps-metrics td{padding:6px 14px;border-bottom:1px solid #ddd}
.ps-metrics td.v{font-weight:700;text-align:right}
"""


def _e(s) -> str:
    return html.escape("" if s is None else str(s))


def sample_banner(cache: Cache) -> str:
    if not cache.is_sample:
        return ""
    return (
        '<div class="ps-banner">SAMPLE DATA - built with a mock model, not Patram. '
        "Replace with the real Kaggle results (data/kaggle_results).</div>"
    )


def fields_html(doc: DemoDoc) -> str:
    parts = ['<div class="ps-wrap">']
    for row in doc.field_rows():
        st = row["status"]
        badge = "READ" if st == "read" else "UNCLEAR"
        if st == "read":
            value = f'<div class="ps-value">{_e(row["value"])}</div>'
            reason = ""
        else:
            value = '<div class="ps-value">Could not be read - get it checked</div>'
            reason = f'<div class="ps-reason">Reason: {_e(row["reason"] or "low confidence")}</div>'
        parts.append(
            f'<div class="ps-field {st}"><span class="ps-badge {st}">{badge}</span>'
            f'<div><div class="ps-label">{_e(row["label"])}</div>{value}{reason}</div></div>'
        )
    if doc.degradation:
        parts.append(f'<div class="ps-meta">Test image degradation: {_e(doc.degradation)}</div>')
    if doc.result.latency_s is not None:
        parts.append(f'<div class="ps-meta">Model time: {doc.result.latency_s:.1f}s</div>')
    parts.append("</div>")
    return "".join(parts)


def summary_html(doc: DemoDoc, lang: str) -> str:
    text = doc.summaries.get(lang)
    if not text:
        return f'<div class="ps-wrap ps-meta">No {LANG_NAMES.get(lang, lang)} summary in this cache.</div>'
    return f'<div class="ps-wrap"><div class="ps-summary" lang="{_e(lang)}">{_e(text)}</div></div>'


def _flatten(d: dict, prefix: str = "") -> list[tuple[str, object]]:
    out = []
    for k, v in d.items():
        key = f"{prefix}{k}"
        if isinstance(v, bool):
            out.append((key, v))
        elif isinstance(v, (int, float)):
            out.append((key, v))
        elif isinstance(v, dict) and not prefix:
            out.extend(_flatten(v, key + "."))
    return out


def metrics_html(cache: Cache, limit: int = 24) -> str:
    rows = _flatten(cache.metrics)[:limit]
    if not rows:
        return '<div class="ps-wrap ps-meta">No metrics.json in this results folder.</div>'
    trs = []
    for k, v in rows:
        if isinstance(v, float):
            vs = f"{v:.3f}" if abs(v) < 10 else f"{v:.1f}"
        else:
            vs = str(v)
        trs.append(f'<tr><td>{_e(k)}</td><td class="v">{_e(vs)}</td></tr>')
    return f'<div class="ps-wrap"><table class="ps-metrics">{"".join(trs)}</table></div>'


SLICE_COLS = (("coverage", "Coverage"), ("silent_error_rate", "Silent error rate"),
              ("abstention_recall", "Unreadable caught"), ("n_silent_errors", "Silent errors"))


def slices_html(cache: Cache, key: str = "by_degradation", order=("clean", "mild", "destructive")) -> str:
    """Pivot table for TL-2's per-slice metrics (rows = slices, columns = headline metrics)."""
    sl = cache.metrics.get(key)
    if not isinstance(sl, dict) or not sl:
        return ""
    rows = [k for k in order if k in sl] + [k for k in sl if k not in order]
    cols = [(c, label) for c, label in SLICE_COLS if any(isinstance(sl[r], dict) and c in sl[r] for r in rows)]
    if not cols:
        return ""

    def cell(v):
        if isinstance(v, float):  # rates are floats in [0, 1]; counts are ints
            return f"{v * 100:.1f}%"
        return _e(v)

    head = "".join(f"<td><b>{_e(label)}</b></td>" for _, label in cols)
    body = "".join(
        f"<tr><td>{_e(r)}</td>" + "".join(f'<td class="v">{cell(sl[r].get(c, ""))}</td>' for c, _ in cols) + "</tr>"
        for r in rows if isinstance(sl[r], dict)
    )
    return f'<div class="ps-wrap"><table class="ps-metrics"><tr><td></td>{head}</tr>{body}</table></div>'
