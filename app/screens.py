"""The three approved phone screens as HTML: Result, Show to someone, Chat. Used by the Gradio demo and the static page.

Design (client-approved canvas): ground #FBF8F2, ink #1C1B19, green #1F6F54, amber #B45309, red #B42318;
Noto Sans Gujarati / Noto Sans Devanagari / Inter; large text, 44 px+ targets. Unclear fields never show a value.
"""
from __future__ import annotations

import base64
import html
import io
import mimetypes
from functools import lru_cache
from pathlib import Path
from typing import Optional

from app.docview import UI, DocView

FONTS_LINK = ('<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700'
              '&family=Noto+Sans+Gujarati:wght@400;600;700&family=Noto+Sans+Devanagari:wght@400;600;700&display=swap">')

CSS = """
.ps-phone{--ground:#FBF8F2;--ink:#1C1B19;--green:#1F6F54;--amber:#B45309;--red:#B42318;--muted:#5C574F;
  width:100%;max-width:420px;margin:0 auto;box-sizing:border-box;background:var(--ground);color:var(--ink);
  font-family:'Noto Sans Gujarati','Noto Sans Devanagari',Inter,system-ui,sans-serif;border-radius:28px;
  padding:20px 20px 24px;display:flex;flex-direction:column;gap:16px;line-height:1.45;text-align:left}
.ps-phone *{box-sizing:border-box}
.ps-phone .en,.ps-phone .ui{font-family:Inter,system-ui,sans-serif}
.ps-top{display:flex;align-items:center;justify-content:space-between;min-height:44px}
.ps-brand{font-family:Inter,system-ui,sans-serif;font-weight:700;font-size:17px}
.ps-langchip{font-size:14px;font-weight:600;background:#EDE7DB;border-radius:999px;padding:8px 14px}
.ps-head{display:flex;gap:14px;align-items:center}
.ps-thumb{width:72px;height:94px;flex-shrink:0;border-radius:8px;border:1px solid #DDD5C6;background:#fff;object-fit:cover;object-position:top}
.ps-headtext{display:flex;flex-direction:column;gap:6px;min-width:0}
.ps-urg{display:inline-flex;align-self:flex-start;align-items:center;gap:6px;color:#fff;font-weight:700;font-size:15px;border-radius:999px;padding:6px 12px}
.ps-urg.urgent{background:var(--red)} .ps-urg.soon{background:var(--amber)}
.ps-urg.normal{background:#E3F1EB;color:var(--green)} .ps-urg.unknown{background:#EDE7DB;color:var(--ink)}
.ps-docname{font-size:22px;font-weight:700;line-height:1.3}
.ps-issuer{font-family:Inter,system-ui,sans-serif;font-size:15px;color:var(--muted);overflow-wrap:anywhere}
.ps-voice{background:var(--green);color:#fff;border-radius:20px;padding:18px;display:flex;flex-direction:column;gap:12px}
.ps-voice audio{width:100%;height:44px}
.ps-voice .noaudio{font-family:Inter,system-ui,sans-serif;font-size:13px;color:#CDE7DC}
.ps-say,.ps-voice .ps-say{font-size:18px;line-height:1.6;color:#fff!important}
.ps-fcards{display:flex;flex-direction:column;gap:8px}
.ps-fcard{display:flex;justify-content:space-between;align-items:center;gap:10px;background:#fff;border:1px solid #E5DED1;border-radius:14px;padding:12px 14px;min-height:56px}
.ps-fcard.unclear{background:#FFF6E8;border:2px solid var(--amber);color:#7A3A06}
.ps-flabel{font-size:14px;color:var(--muted)} .ps-fcard.unclear .ps-flabel{color:#7A3A06}
.ps-fvalue{font-size:18px;font-weight:700;overflow-wrap:anywhere}
.ps-fnote{font-family:Inter,system-ui,sans-serif;font-size:13px;color:#7A3A06}
.ps-chip{flex-shrink:0;font-family:Inter,system-ui,sans-serif;font-size:13px;font-weight:600;border-radius:999px;padding:6px 10px;white-space:nowrap}
.ps-chip.read{color:var(--green);background:#E3F1EB}
.ps-chip.unclear{color:#fff;background:var(--amber);font-weight:700}
.ps-actions{display:flex;gap:10px;margin-top:4px}
.ps-btn{flex:1;min-height:56px;border-radius:16px;display:flex;align-items:center;justify-content:center;font-size:17px;font-weight:700;text-decoration:none}
.ps-btn.ps-bdark{background:var(--ink);color:#fff} .ps-btn.ps-blight{background:#EDE7DB;color:var(--ink)}
/* show to someone */
.ps-phone.ps-dark{background:#1C1B19;color:#1C1B19}
.ps-turn{font-family:Inter,system-ui,sans-serif;font-size:15px;color:#D6D0C4;text-align:center}
.ps-card{background:#FBF8F2;border-radius:24px;padding:22px;display:flex;flex-direction:column;gap:16px}
.ps-card h2{margin:0;font-size:30px;line-height:1.25;font-weight:700;color:#1C1B19}
.ps-sub-hi{font-family:'Noto Sans Devanagari',sans-serif;font-size:19px;color:#5C574F}
.ps-sub-en{font-family:Inter,system-ui,sans-serif;font-size:16px;color:#5C574F}
.ps-docmeta{font-family:Inter,system-ui,sans-serif;font-size:15px;color:#5C574F}
.ps-ucard{border:3px solid var(--amber);border-radius:18px;background:#fff;padding:16px;display:flex;flex-direction:column;gap:12px}
.ps-uhead{display:flex;align-items:baseline;justify-content:space-between;gap:8px;color:#7A3A06}
.ps-uhead .l{font-size:26px;font-weight:700} .ps-uhead .e{font-family:Inter,system-ui,sans-serif;font-size:16px;font-weight:700}
.ps-utext{font-family:Inter,system-ui,sans-serif;font-size:16px;line-height:1.5;color:#3B3833}
.ps-zoom summary{list-style:none;cursor:zoom-in} .ps-zoom summary::-webkit-details-marker{display:none}
.ps-zoom img{display:block;width:100%;border-radius:10px;border:1px solid #DDD5C6}
.ps-zoom .hint{font-family:Inter,system-ui,sans-serif;font-size:13px;color:#5C574F;margin-top:4px}
.ps-zoom[open] summary{cursor:zoom-out} .ps-zoom[open] .full{overflow:auto;max-height:70vh;border-radius:10px;margin-top:8px}
.ps-zoom[open] .full img{width:240%;max-width:none}
.ps-okbox{background:#E3F1EB;border-radius:14px;padding:14px 16px;display:flex;flex-direction:column;gap:4px}
.ps-okbox .t{font-family:Inter,system-ui,sans-serif;font-size:14px;font-weight:600;color:var(--green)}
.ps-okbox .r{font-size:17px;font-weight:600;color:#1C1B19}
.ps-allclear{font-family:Inter,system-ui,sans-serif;font-size:17px;color:var(--green);font-weight:600}
.ps-done{display:flex;min-height:56px;border-radius:16px;background:#fff;color:#1C1B19;text-decoration:none;align-items:center;justify-content:center;font-size:18px;font-weight:700}
/* chat */
.ps-chat{background:#EFE9DE;padding:0;gap:0;overflow:hidden}
.ps-chathead{background:var(--green);color:#fff;padding:14px 16px;display:flex;align-items:center;gap:12px}
.ps-avatar{width:40px;height:40px;border-radius:999px;background:#fff;color:var(--green);display:flex;align-items:center;justify-content:center;font-family:Inter,system-ui,sans-serif;font-weight:700;font-size:15px}
.ps-chathead .n{font-family:Inter,system-ui,sans-serif;font-weight:700;font-size:16px}
.ps-chathead .s{font-family:Inter,system-ui,sans-serif;font-size:12px;color:#CDE7DC}
.ps-msgs{padding:16px 14px;display:flex;flex-direction:column;gap:12px}
.ps-b{max-width:84%;border-radius:16px;padding:10px 12px;font-size:16px;line-height:1.55;display:flex;flex-direction:column;gap:8px}
.ps-b.me{align-self:flex-end;background:#D9F2E6;border-radius:16px 16px 4px 16px}
.ps-b.bot{align-self:flex-start;background:#fff;border-radius:16px 16px 16px 4px}
.ps-b.photo{padding:6px;width:180px}
.ps-b.photo img{width:100%;height:170px;object-fit:cover;object-position:top;border-radius:12px;display:block}
.ps-b audio{width:240px;max-width:100%;height:40px}
.ps-tag{font-family:Inter,system-ui,sans-serif;font-size:13px;font-weight:600}
.ps-tag.ok{color:var(--green)} .ps-tag.warn{color:var(--amber)}
"""


def _e(s) -> str:
    return html.escape("" if s is None else str(s))


@lru_cache(maxsize=256)
def data_uri(path: Optional[str], max_px: int = 0) -> Optional[str]:
    """File as a data: URI (images optionally downscaled so pages stay light)."""
    if not path or not Path(path).exists():
        return None
    mime = mimetypes.guess_type(path)[0] or "application/octet-stream"
    data = Path(path).read_bytes()
    if max_px and mime.startswith("image/"):
        try:
            from PIL import Image

            im = Image.open(io.BytesIO(data)).convert("RGB")
            im.thumbnail((max_px, max_px * 2))
            buf = io.BytesIO()
            im.save(buf, "JPEG", quality=82)
            data, mime = buf.getvalue(), "image/jpeg"
        except Exception:  # noqa: BLE001 - fall back to the original bytes
            pass
    return f"data:{mime};base64,{base64.b64encode(data).decode('ascii')}"


def _audio(path: Optional[str], cls: str = "") -> str:
    uri = data_uri(path)
    return f'<audio class="{cls}" controls preload="none" src="{uri}"></audio>' if uri else ""


def urgency_chip(v: DocView, small: bool = False) -> str:
    if not v.urgency_label:
        return ""
    style = ' style="font-size:13px;padding:4px 10px"' if small else ""
    icon = ('<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" '
            'stroke-linecap="round" aria-hidden="true"><circle cx="12" cy="12" r="9"/><path d="M12 7v5l3 2"/></svg>')
    return f'<span class="ps-urg {_e(v.urgency_level)}"{style}>{"" if small else icon}{_e(v.urgency_label)}</span>'


def _field_card(f, lang: str) -> str:
    if f.status == "read":
        chip = "✓ Read twice" if f.verified else "Read"
        note = f'<div class="ps-fnote" style="color:#5C574F">{_e(f.reason)}</div>' if f.reason else ""
        return (f'<div class="ps-fcard read" data-field="{_e(f.name)}"><div><div class="ps-flabel">{_e(f.label)}</div>'
                f'<div class="ps-fvalue">{_e(f.value)}</div>{note}</div><span class="ps-chip read">{chip}</span></div>')
    return (f'<div class="ps-fcard unclear" data-field="{_e(f.name)}"><div><div class="ps-flabel">{_e(f.label)}</div>'
            f'<div class="ps-fvalue">{_e(UI[lang]["unclear_value"])}</div>'
            f'<div class="ps-fnote">{_e(_short_reason(f.reason))} · not guessed</div></div>'
            f'<span class="ps-chip unclear">Unclear</span></div>')


def _short_reason(reason: Optional[str]) -> str:
    r = (reason or "could not be read").strip()
    return r[:1].upper() + r[1:] if r else r


def result_screen(v: DocView, with_actions: bool = True, show_href: str = "#", chat_href: str = "#") -> str:
    thumb = data_uri(v.image, 220)
    thumb_html = f'<img class="ps-thumb" alt="Photo of the paper" src="{thumb}">' if thumb else ""
    audio = _audio(v.audio) or '<div class="noaudio">Voice not recorded for this document - read the text below.</div>'
    actions = ""
    if with_actions:
        actions = (f'<div class="ps-actions"><a class="ps-btn ps-bdark" href="{show_href}">{_e(UI[v.lang]["show"])}</a>'
                   f'<a class="ps-btn ps-blight" href="{chat_href}">{_e(UI[v.lang]["ask"])}</a></div>')
    return (
        f'<div class="ps-phone" lang="{_e(v.lang)}" data-view="result" data-doc="{_e(v.doc_id)}">'
        f'<div class="ps-top"><span class="ps-brand">Padhke Sunao</span><span class="ps-langchip">{_e(UI[v.lang]["lang"])}</span></div>'
        f'<div class="ps-head">{thumb_html}<div class="ps-headtext">{urgency_chip(v)}'
        f'<div class="ps-docname">{_e(v.doc_name)}</div>'
        f'{f"<div class=ps-issuer>{_e(v.issuer)}</div>" if v.issuer else ""}</div></div>'
        f'<div class="ps-voice">{audio}<div class="ps-say">{_e(v.summary)}</div></div>'
        f'<div class="ps-fcards">{"".join(_field_card(f, v.lang) for f in v.fields)}</div>{actions}</div>'
    )


def show_screen(v: DocView, done_href: Optional[str] = None) -> str:
    unclear = [f for f in v.fields if f.status == "unclear"]
    read = [f for f in v.fields if f.status == "read" and f.name != "doc_type"]
    full = data_uri(v.image, 1400)
    cards = []
    for f in unclear:
        en_label = UI["en"]["fields"][f.name]
        zoom = ""
        if full:
            zoom = (f'<details class="ps-zoom"><summary><img alt="Photo of the paper - tap to zoom" src="{full}">'
                    f'<div class="hint">Tap the photo to zoom in</div></summary>'
                    f'<div class="full"><img alt="Zoomed photo of the paper" src="{full}"></div></details>')
        cards.append(
            f'<div class="ps-ucard" data-field="{_e(f.name)}"><div class="ps-uhead"><span class="l">{_e(f.label)}</span>'
            f'<span class="e">{_e(en_label)}</span></div>{zoom}'
            f'<div class="ps-utext">The app could not read this. It did not guess. '
            f'Please read the {_e(en_label.lower())} from the paper and tell them.</div></div>')
    if not unclear:
        cards.append('<div class="ps-allclear">Everything on this paper was read clearly. Nothing needs checking.</div>')
    ok = ""
    if read:
        rows = "".join(f'<div class="r">{_e(f.label)}: {_e(f.value)}</div>' for f in read)
        ok = f'<div class="ps-okbox"><div class="t">Already read clearly</div>{rows}</div>'
    meta = " · ".join(x for x in (_en_doc(v), v.issuer) if x)
    done = (f'<a class="ps-done" href="{done_href}">{_e(UI[v.lang]["done"])}{"" if v.lang == "en" else " · Done"}</a>'
            if done_href is not None else "")
    return (
        f'<div class="ps-phone ps-dark" data-view="show" data-doc="{_e(v.doc_id)}">'
        f'<div class="ps-turn">Turn the phone towards them</div>'
        f'<div class="ps-card"><div><h2 lang="gu">{_e(UI["gu"]["check_title"])}</h2>'
        f'<div class="ps-sub-hi" lang="hi">{_e(UI["hi"]["check_title"])}</div>'
        f'<div class="ps-sub-en">{_e(UI["en"]["check_title"])}</div></div>'
        f'<div class="ps-docmeta">{_e(meta)}</div>{"".join(cards)}{ok}</div>{done}</div>'
    )


def _en_doc(v: DocView) -> str:
    from app.docview import doc_name

    return doc_name(v.doc_type, "en")


# ----------------------------------------------------------------------------- chat
def chat_start(v: DocView) -> list[dict]:
    """Opening of the conversation: the user's photo, then the bot's voice note (urgency + summary)."""
    return [{"role": "user", "kind": "photo"}, {"role": "bot", "kind": "voice"}]


def chat_screen(v: DocView, history: list[dict]) -> str:
    msgs = []
    for m in history:
        if m.get("kind") == "photo":
            thumb = data_uri(v.image, 360)
            img = f'<img alt="Photo of the paper" src="{thumb}">' if thumb else "Photo"
            msgs.append(f'<div class="ps-b me photo">{img}</div>')
        elif m.get("kind") == "voice":
            msgs.append(f'<div class="ps-b bot">{urgency_chip(v, small=True)}{_audio(v.audio)}'
                        f'<div>{_e(v.summary)}</div></div>')
        elif m["role"] == "user":
            msgs.append(f'<div class="ps-b me">{_e(m["text"])}</div>')
        else:
            tag = ""
            if m.get("status") == "read" and m.get("verified"):
                tag = '<div class="ps-tag ok">✓ Read twice from the paper</div>'
            elif m.get("status") == "read":
                tag = '<div class="ps-tag ok">✓ Read from the paper</div>'
            elif m.get("status") == "unclear":
                tag = '<div class="ps-tag warn">Unclear on the paper · not guessed</div>'
            msgs.append(f'<div class="ps-b bot"><div>{_e(m["text"])}</div>{tag}</div>')
    return (
        f'<div class="ps-phone ps-chat" data-view="chat" data-doc="{_e(v.doc_id)}">'
        f'<div class="ps-chathead"><span class="ps-avatar">PS</span><div><div class="n">Padhke Sunao</div>'
        f'<div class="s">Send a photo of any paper</div></div></div>'
        f'<div class="ps-msgs">{"".join(msgs)}</div></div>'
    )


def answer_message(v: DocView, ans) -> dict:
    """An Answer from padhke_sunao.qa as a chat message. Verified = the answered field passed the second reading."""
    return {"role": "bot", "text": ans.text, "status": ans.status, "field": ans.field,
            "verified": bool(ans.field and ans.field in v.verified)}
