"""Drawing primitives for synthetic documents.

`Page` wraps a Pillow image and records the pixel bounding box of every
occurrence of each extracted field's VALUE, so destructive degradations can
target exactly that field.
"""
from __future__ import annotations

import math
import os
import random
from functools import lru_cache
from typing import Optional

from PIL import Image, ImageDraw, ImageFont

PAGE_W, PAGE_H = 1240, 1754  # A4 at 150 dpi

_FONT_DIRS = [
    "/usr/share/fonts/truetype/dejavu",
    "/usr/share/fonts/truetype/liberation",
    "/usr/share/fonts/truetype/google-fonts/ofl/comicrelief",
    "/usr/share/fonts/truetype",
    "/usr/local/share/fonts",
]

# logical name -> candidate file names (first found wins). Sans fonts carry the
# rupee glyph; Liberation Serif does not, so serif documents print "Rs.".
_FONTS = {
    "sans": ["LiberationSans-Regular.ttf", "DejaVuSans.ttf"],
    "sans-bold": ["LiberationSans-Bold.ttf", "DejaVuSans-Bold.ttf"],
    "sans-italic": ["LiberationSans-Italic.ttf", "DejaVuSans-Oblique.ttf"],
    "dsans": ["DejaVuSans.ttf", "LiberationSans-Regular.ttf"],
    "dsans-bold": ["DejaVuSans-Bold.ttf", "LiberationSans-Bold.ttf"],
    "dserif": ["DejaVuSerif.ttf", "DejaVuSans.ttf"],
    "cond": ["DejaVuSansCondensed.ttf", "LiberationSansNarrow-Regular.ttf", "DejaVuSans.ttf"],
    "cond-bold": ["DejaVuSansCondensed-Bold.ttf", "LiberationSansNarrow-Bold.ttf", "DejaVuSans-Bold.ttf"],
    "serif": ["LiberationSerif-Regular.ttf", "DejaVuSerif.ttf"],
    "serif-bold": ["LiberationSerif-Bold.ttf", "DejaVuSerif-Bold.ttf"],
    "serif-italic": ["LiberationSerif-Italic.ttf", "DejaVuSerif-Italic.ttf"],
    "mono": ["LiberationMono-Regular.ttf", "DejaVuSansMono.ttf"],
    "hand": ["ComicRelief-Regular.ttf", "DejaVuSans-Oblique.ttf"],
}


def _find(fname: str) -> Optional[str]:
    for d in _FONT_DIRS:
        for root, _dirs, files in os.walk(d):
            if fname in files:
                return os.path.join(root, fname)
    return None


@lru_cache(maxsize=None)
def font(name: str, size: int) -> ImageFont.FreeTypeFont:
    for cand in _FONTS[name]:
        p = _find(cand)
        if p:
            return ImageFont.truetype(p, size)
    return ImageFont.load_default(size)


INK = (25, 25, 30)
GREY = (90, 90, 95)
BLUE_INK = (25, 45, 140)
STAMP_RED = (200, 30, 40)


class Page:
    def __init__(self, w: int = PAGE_W, h: int = PAGE_H, paper=(252, 251, 247)):
        self.img = Image.new("RGB", (w, h), paper)
        self.draw = ImageDraw.Draw(self.img)
        self.w, self.h = w, h
        self.boxes: dict[str, list[tuple[int, int, int, int]]] = {}

    # ---- text -------------------------------------------------------------
    def text(self, xy, s, fnt="sans", size=22, fill=INK, field=None, anchor="la"):
        if "\u20b9" in s and not fnt.startswith("dsans"):
            box = self._text_rupee(xy, s, fnt, size, fill, anchor)
        else:
            f = font(fnt, size)
            self.draw.text(xy, s, font=f, fill=fill, anchor=anchor)
            box = self.draw.textbbox(xy, s, font=f, anchor=anchor)
        if field:
            self.mark(field, box)
        return box

    def _text_rupee(self, xy, s, fnt, size, fill, anchor):
        """Liberation fonts lack the rupee sign: draw it with the matching DejaVu face."""
        rfont = "dsans-bold" if "bold" in fnt else ("dserif" if fnt.startswith("serif") else "dsans")
        segs, buf = [], ""
        for ch in s:
            if ch == "\u20b9":
                if buf:
                    segs.append((buf, fnt))
                segs.append((ch, rfont))
                buf = ""
            else:
                buf += ch
        if buf:
            segs.append((buf, fnt))
        total = sum(font(fn, size).getlength(t) for t, fn in segs)
        x, y = xy
        h = anchor[0]
        x = x - total / 2 if h == "m" else (x - total if h == "r" else x)
        va = "l" + anchor[1]
        boxes = []
        for t, fn in segs:
            f = font(fn, size)
            self.draw.text((x, y), t, font=f, fill=fill, anchor=va)
            boxes.append(self.draw.textbbox((x, y), t, font=f, anchor=va))
            x += f.getlength(t)
        return (min(b[0] for b in boxes), min(b[1] for b in boxes), max(b[2] for b in boxes), max(b[3] for b in boxes))

    def mark(self, field, box):
        x0, y0, x1, y1 = (int(v) for v in box)
        self.boxes.setdefault(field, []).append((x0 - 3, y0 - 3, x1 + 3, y1 + 3))

    def runs(self, xy, parts, size=22, fnt="sans", fill=INK):
        """Draw consecutive text runs on one line. parts = [(text, field|None, font|None)]."""
        x, y = xy
        for s, fld, fn in parts:
            b = self.text((x, y), s, fnt=fn or fnt, size=size, fill=fill, field=fld)
            x = b[2]
        return x

    def width(self, s, fnt="sans", size=22):
        return font(fnt, size).getlength(s)

    def wrap(self, xy, s, maxw, fnt="sans", size=20, fill=INK, lh=1.35):
        x, y = xy
        words, line = s.split(), ""
        for w_ in words:
            t = (line + " " + w_).strip()
            if self.width(t, fnt, size) > maxw and line:
                self.text((x, y), line, fnt, size, fill)
                y += int(size * lh)
                line = w_
            else:
                line = t
        if line:
            self.text((x, y), line, fnt, size, fill)
            y += int(size * lh)
        return y

    # ---- shapes -------------------------------------------------------------
    def hline(self, y, x0=70, x1=None, width=2, fill=INK):
        self.draw.line([(x0, y), (x1 or self.w - 70, y)], fill=fill, width=width)

    def rect(self, box, outline=INK, width=2, fill=None):
        self.draw.rectangle(box, outline=outline, width=width, fill=fill)

    def table(self, x, y, col_w, rows, size=19, row_h=36, header_fill=(225, 228, 235),
              fnt="sans", bold="sans-bold", fields=None):
        """rows[0] is header. fields maps (r, c) -> field name for value cells."""
        fields = fields or {}
        tw = sum(col_w)
        for r, row in enumerate(rows):
            yy = y + r * row_h
            if r == 0 and header_fill:
                self.draw.rectangle([x, yy, x + tw, yy + row_h], fill=header_fill)
            xx = x
            for c, cell in enumerate(row):
                right = c > 0 and _is_num(cell)
                fn = bold if r == 0 or (r, c) in fields else fnt
                if right:
                    self.text((xx + col_w[c] - 10, yy + row_h // 2), cell, fn, size,
                              field=fields.get((r, c)), anchor="rm")
                else:
                    self.text((xx + 10, yy + row_h // 2), cell, fn, size,
                              field=fields.get((r, c)), anchor="lm")
                xx += col_w[c]
        h = row_h * len(rows)
        self.draw.rectangle([x, y, x + tw, y + h], outline=INK, width=2)
        for r in range(1, len(rows)):
            self.draw.line([(x, y + r * row_h), (x + tw, y + r * row_h)], fill=(120, 120, 125), width=1)
        xx = x
        for cw in col_w[:-1]:
            xx += cw
            self.draw.line([(xx, y), (xx, y + h)], fill=(120, 120, 125), width=1)
        return y + h

    # ---- decorations -----------------------------------------------------------
    def logo(self, x, y, initials, color, r=42):
        """Generic fictional emblem: concentric circle + initials (no real logo)."""
        d = self.draw
        d.ellipse([x, y, x + 2 * r, y + 2 * r], fill=color)
        d.ellipse([x + 6, y + 6, x + 2 * r - 6, y + 2 * r - 6], outline=(255, 255, 255), width=3)
        self.text((x + r, y + r), initials, "sans-bold", int(r * 0.7), fill=(255, 255, 255), anchor="mm")

    def synthetic_mark(self):
        s = "SYNTHETIC SAMPLE"
        self.text((self.w - 18, self.h - 14), s, "sans-bold", 15, fill=(170, 60, 60), anchor="rd")

    def stamp(self, cx, cy, ring_text, center_text, rng: random.Random, r=95, color=STAMP_RED):
        """Red circular rubber stamp, slightly rotated and faded, alpha-blended."""
        size = 2 * r + 20
        layer = Image.new("RGBA", (size, size), (0, 0, 0, 0))
        d = ImageDraw.Draw(layer)
        c = size // 2
        col = color + (255,)
        d.ellipse([c - r, c - r, c + r, c + r], outline=col, width=5)
        d.ellipse([c - r + 12, c - r + 12, c + r - 12, c + r - 12], outline=col, width=2)
        n = len(ring_text)
        span = 320.0
        arc = 2 * math.pi * (r - 25) * span / 360
        f = font("sans-bold", int(max(11, min(18, arc / n * 1.45))))
        for i, ch in enumerate(ring_text):
            ang = -90 - span / 2 + span * (i + 0.5) / n
            a = math.radians(ang)
            rr = r - 25
            px, py = c + rr * math.cos(a), c + rr * math.sin(a)
            g = Image.new("RGBA", (30, 30), (0, 0, 0, 0))
            ImageDraw.Draw(g).text((15, 15), ch, font=f, fill=col, anchor="mm")
            g = g.rotate(-(ang + 90), resample=Image.BICUBIC)
            layer.alpha_composite(g, (int(px - 15), int(py - 15)))
        lines = center_text.split("\n")
        for i, ln in enumerate(lines):
            d.text((c, c + (i - (len(lines) - 1) / 2) * 22), ln, font=font("sans-bold", 17 if r < 90 else 19), fill=col, anchor="mm")
        layer = layer.rotate(rng.uniform(-25, 25), resample=Image.BICUBIC)
        # fade unevenly like a real rubber stamp
        import numpy as np
        a = np.asarray(layer).copy()
        rs = np.random.RandomState(rng.randrange(1 << 30))
        fade = rs.uniform(0.45, 1.0, size=(size // 8 + 1, size // 8 + 1))
        fade = np.kron(fade, np.ones((8, 8)))[:size, :size]
        a[..., 3] = (a[..., 3] * fade * 0.85).astype("uint8")
        self.img.paste(Image.fromarray(a), (int(cx - c), int(cy - c)), Image.fromarray(a))

    def signature(self, x, y, rng: random.Random, w=220, h=60, color=BLUE_INK):
        """Scribbled cursive signature: Catmull-Rom spline through jittered loop points."""
        ctrl = []
        n = rng.randint(6, 9)
        for i in range(n):
            t = i / (n - 1)
            cx = x + t * w
            ctrl.append((cx, y + h * rng.uniform(0.55, 0.95)))
            if rng.random() < 0.6:  # a loop: up and back
                ctrl.append((cx + rng.uniform(8, 22), y + h * rng.uniform(0.0, 0.3)))
                ctrl.append((cx - rng.uniform(2, 10), y + h * rng.uniform(0.35, 0.6)))
        pts = []
        P = [ctrl[0]] + ctrl + [ctrl[-1]]
        for i in range(1, len(P) - 2):
            p0, p1, p2, p3 = P[i - 1], P[i], P[i + 1], P[i + 2]
            for k in range(10):
                t = k / 10
                t2, t3 = t * t, t * t * t
                pts.append(tuple(0.5 * (2 * p1[j] + (-p0[j] + p2[j]) * t + (2 * p0[j] - 5 * p1[j] + 4 * p2[j] - p3[j]) * t2
                                        + (-p0[j] + 3 * p1[j] - 3 * p2[j] + p3[j]) * t3) for j in range(2)))
        self.draw.line(pts, fill=color, width=3, joint="curve")
        self.draw.line([(x - 5, y + h + 6), (x + w * rng.uniform(0.7, 1.0), y + h + rng.uniform(-6, 2))], fill=color, width=2)

    def handwriting(self, x, y, s, rng: random.Random, size=30, color=BLUE_INK):
        """Hand-written-style note: per-character jitter and rotation in a casual font."""
        f = font("hand", size)
        xx = x
        for ch in s:
            if ch == " ":
                xx += size * 0.35
                continue
            g = Image.new("RGBA", (size * 2, size * 2), (0, 0, 0, 0))
            ImageDraw.Draw(g).text((size, size), ch, font=f, fill=color + (235,), anchor="mm")
            g = g.rotate(rng.uniform(-12, 12), resample=Image.BICUBIC)
            self.img.paste(g, (int(xx - size + f.getlength(ch) / 2), int(y + rng.uniform(-3, 3) - size)), g)
            xx += f.getlength(ch) * rng.uniform(0.95, 1.1)
        return xx


def _is_num(s: str) -> bool:
    if s.startswith("₹"):
        return False
    t = s.replace(",", "").replace("Rs.", "").replace("-", "").strip()
    try:
        float(t)
        return True
    except ValueError:
        return False
