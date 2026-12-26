"""Image degradations.

MILD (all fields must stay readable): blur, jpeg, rotate, lowlight, perspective.
DESTRUCTIVE (one specific field becomes unreadable; caller adds it to
GroundTruth.unreadable): smudge, tear, localblur. Destructive ops cover EVERY
recorded occurrence of the field's value (boxes from canvas.Page), so the value
cannot be recovered from a duplicate elsewhere on the page.
"""
from __future__ import annotations

import io
import random

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

Box = tuple[int, int, int, int]
TABLE_BG = (92, 70, 52)  # dark wooden table seen around phone photos

# --------------------------------------------------------------------------- mild


def blur(img: Image.Image, rng: random.Random) -> tuple[Image.Image, str]:
    r = round(rng.uniform(0.8, 1.4), 1)
    return img.filter(ImageFilter.GaussianBlur(r)), f"blur={r}"


def jpeg(img: Image.Image, rng: random.Random) -> tuple[Image.Image, str]:
    q = rng.randint(22, 35)
    buf = io.BytesIO()
    img.save(buf, "JPEG", quality=q)
    return Image.open(io.BytesIO(buf.getvalue())).convert("RGB"), f"jpeg={q}"


def rotate(img: Image.Image, rng: random.Random) -> tuple[Image.Image, str]:
    a = round(rng.choice([-1, 1]) * rng.uniform(1.0, 3.0), 1)
    out = img.rotate(a, resample=Image.BICUBIC, expand=False, fillcolor=TABLE_BG)
    return out, f"rotate={a}"


def lowlight(img: Image.Image, rng: random.Random) -> tuple[Image.Image, str]:
    g = round(rng.uniform(0.55, 0.7), 2)
    a = np.asarray(img).astype(np.float32) / 255.0
    h, w = a.shape[:2]
    yy, xx = np.mgrid[0:h, 0:w]
    cx, cy = rng.uniform(0.3, 0.7) * w, rng.uniform(0.2, 0.5) * h
    d = np.sqrt(((xx - cx) / w) ** 2 + ((yy - cy) / h) ** 2)
    vign = 1.0 - 0.45 * np.clip(d / 0.8, 0, 1)
    tint = np.array([1.0, 0.93, 0.78])  # warm indoor bulb
    a = (a ** 1.25) * g * vign[..., None] * tint
    rs = np.random.RandomState(rng.randrange(1 << 30))
    a = a + rs.normal(0, 0.025, a.shape)
    return Image.fromarray((np.clip(a, 0, 1) * 255).astype(np.uint8)), f"lowlight={g}"


def _perspective_coeffs(src, dst):
    # solve for coefficients mapping dst -> src (what PIL expects)
    m = []
    for (x, y), (u, v) in zip(dst, src):
        m.append([x, y, 1, 0, 0, 0, -u * x, -u * y])
        m.append([0, 0, 0, x, y, 1, -v * x, -v * y])
    A = np.array(m, dtype=np.float64)
    b = np.array([c for p in src for c in p], dtype=np.float64)
    return np.linalg.solve(A, b).tolist()


def perspective(img: Image.Image, rng: random.Random) -> tuple[Image.Image, str]:
    """Phone photo of the page lying on a table: page shrinks and skews inside the frame."""
    w, h = img.size
    j = lambda s: rng.uniform(0.02, s)  # noqa: E731
    dst = [(w * j(0.07), h * j(0.05)), (w * (1 - j(0.07)), h * j(0.05)),
           (w * (1 - j(0.04)), h * (1 - j(0.04))), (w * j(0.04), h * (1 - j(0.04)))]
    src = [(0, 0), (w, 0), (w, h), (0, h)]
    coeffs = _perspective_coeffs(src, dst)
    rs = np.random.RandomState(rng.randrange(1 << 30))
    bg = np.ones((h, w, 3), np.float32) * np.array(TABLE_BG, np.float32)
    bg += rs.normal(0, 10, (h, 1, 1)) + rs.normal(0, 6, (h, w, 1))  # wood grain
    bg = Image.fromarray(np.clip(bg, 0, 255).astype(np.uint8))
    warped = img.transform((w, h), Image.PERSPECTIVE, coeffs, Image.BICUBIC)
    mask = Image.new("L", (w, h), 255).transform((w, h), Image.PERSPECTIVE, coeffs, Image.BICUBIC)
    # soft shadow under the page
    shadow = mask.filter(ImageFilter.GaussianBlur(12))
    bg = Image.composite(Image.new("RGB", (w, h), (40, 30, 22)), bg, shadow.point(lambda v: v * 0.6))
    bg.paste(warped, (0, 0), mask)
    return bg, "perspective"


MILD = {"blur": blur, "jpeg": jpeg, "rotate": rotate, "lowlight": lowlight, "perspective": perspective}


def apply_mild(img: Image.Image, rng: random.Random, ops: list[str]) -> tuple[Image.Image, str]:
    parts = []
    for op in ops:
        img, desc = MILD[op](img, rng)
        parts.append(desc)
    return img, "mild:" + "+".join(parts)


# --------------------------------------------------------------------------- destructive


def _pad(box: Box, px: int, size) -> Box:
    w, h = size
    return (max(0, box[0] - px), max(0, box[1] - px), min(w, box[2] + px), min(h, box[3] + px))


def _blob_mask(size, box: Box, rng: random.Random, pad_x=14, pad_y=6) -> Image.Image:
    """Irregular ink-blot mask fully covering `box`, spreading mostly sideways so that
    neighbouring text lines stay intact."""
    m = Image.new("L", size, 0)
    d = ImageDraw.Draw(m)
    bx0, by0, bx1, by1 = box
    W, H = size
    x0, y0, x1, y1 = max(0, bx0 - pad_x), max(0, by0 - pad_y), min(W, bx1 + pad_x), min(H, by1 + pad_y)
    d.rounded_rectangle([x0, y0, x1, y1], radius=8, fill=255)
    bw, bh = bx1 - bx0, by1 - by0
    for _ in range(int(6 + bw / 25)):
        cx, cy = rng.uniform(bx0, bx1), rng.uniform(by0 + 0.3 * bh, by1 - 0.3 * bh)
        rx, ry = rng.uniform(0.1, 0.3) * bw + 8, rng.uniform(0.3, 0.6) * bh
        d.ellipse([cx - rx, cy - ry, cx + rx, cy + ry], fill=255)
    for _ in range(rng.randint(3, 7)):  # splatter drops beside the blot
        cx, cy = rng.choice([rng.uniform(x0 - 50, x0), rng.uniform(x1, x1 + 50)]), rng.uniform(by0, by1)
        r = rng.uniform(3, 8)
        d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=255)
    return m.filter(ImageFilter.GaussianBlur(2)).point(lambda v: 255 if v > 110 else int(v * 2.2))


def smudge(img: Image.Image, boxes: list[Box], rng: random.Random) -> Image.Image:
    """Ink / tea stain over every occurrence: opaque at the centre, translucent edges."""
    ink = rng.choice([(28, 34, 82), (54, 36, 24), (20, 20, 25)])
    out = img.copy()
    for b in boxes:
        m = _blob_mask(img.size, b, rng)
        core = Image.new("L", img.size, 0)
        ImageDraw.Draw(core).rounded_rectangle(_pad(b, 6, img.size), radius=6, fill=255)
        alpha = Image.fromarray(np.maximum(np.asarray(m) * 0.92, np.asarray(core)).astype(np.uint8))
        # mottled ink texture (no trace of the text underneath: fully opaque core)
        rs = np.random.RandomState(rng.randrange(1 << 30))
        w, h = img.size
        tex = rs.normal(0, 1, (h // 16 + 2, w // 16 + 2))
        tex = np.kron(tex, np.ones((16, 16)))[:h, :w]
        layer = np.clip(np.array(ink, np.float32)[None, None, :] * (1 + 0.18 * tex[..., None]), 0, 255)
        layer = Image.fromarray(layer.astype(np.uint8)).filter(ImageFilter.GaussianBlur(4))
        out = Image.composite(layer, out, alpha)
    return out


def localblur(img: Image.Image, boxes: list[Box], rng: random.Random) -> Image.Image:
    """Heavy blur (water damage / out-of-focus patch) over every occurrence."""
    out = img.copy()
    for b in boxes:
        x0, y0, x1, y1 = _pad(b, 12, img.size)
        reg = out.crop((x0, y0, x1, y1))
        rw, rh = reg.size
        small = reg.resize((max(1, rw // 14), max(1, rh // 14)), Image.BILINEAR)
        reg = small.resize((rw, rh), Image.BICUBIC).filter(ImageFilter.GaussianBlur(9))
        m = Image.new("L", (rw, rh), 0)
        ImageDraw.Draw(m).rounded_rectangle([0, 0, rw - 1, rh - 1], radius=10, fill=255)
        out.paste(reg, (x0, y0), m.filter(ImageFilter.GaussianBlur(2)))
    return out


def tear(img: Image.Image, boxes: list[Box], rng: random.Random) -> Image.Image:
    """Torn-off piece of paper from the nearest side edge removing the first occurrence;
    any further occurrences get an ink blot."""
    w, h = img.size
    x0, y0, x1, y1 = boxes[0]
    from_left = (x0 + x1) / 2 < w / 2
    top, bot = y0 - rng.randint(8, 18), y1 + rng.randint(8, 18)
    reach = (x1 + rng.randint(25, 60)) if from_left else (x0 - rng.randint(25, 60))
    edge = 0 if from_left else w
    pts = [(edge, top - 60)]
    n = 18
    # ragged diagonal into the page, then along past the field, then back out
    for i in range(n + 1):
        t = i / n
        y = top + (bot - top) * t
        bulge = reach + (rng.uniform(-14, 14))
        x = bulge if 0.15 < t < 0.85 else (edge + (bulge - edge) * (t / 0.15 if t <= 0.15 else (1 - t) / 0.15))
        pts.append((x, y))
    pts.append((edge, bot + 60))
    mask = Image.new("L", (w, h), 0)
    ImageDraw.Draw(mask).polygon(pts, fill=255)
    # paper fibre edge: slightly whiter band just outside the tear
    fibre = mask.filter(ImageFilter.MaxFilter(7))
    out = Image.composite(Image.new("RGB", (w, h), (238, 236, 228)), img, fibre)
    shadow = mask.filter(ImageFilter.GaussianBlur(5))
    out = Image.composite(Image.new("RGB", (w, h), TABLE_BG), out, shadow.point(lambda v: 255 if v > 128 else v))
    if len(boxes) > 1:
        out = smudge(out, boxes[1:], rng)
    return out


DESTRUCTIVE = {"smudge": smudge, "tear": tear, "localblur": localblur}


def apply_destructive(img, boxes: dict[str, list[Box]], field: str, op: str, rng: random.Random):
    if field not in boxes or not boxes[field]:
        raise ValueError(f"no bounding box recorded for field {field!r}")
    return DESTRUCTIVE[op](img, boxes[field], rng), f"{op}:{field}"


# --------------------------------------------------------------------------- save


def save_jpeg(img: Image.Image, path, max_bytes: int = 240_000) -> int:
    """Save with the highest quality that fits under max_bytes. Returns final size."""
    for q in (88, 84, 80, 75, 70, 65, 60, 55, 50):
        buf = io.BytesIO()
        img.save(buf, "JPEG", quality=q, optimize=True)
        if buf.tell() <= max_bytes:
            break
    else:
        img = img.resize((img.width * 3 // 4, img.height * 3 // 4), Image.LANCZOS)
        buf = io.BytesIO()
        img.save(buf, "JPEG", quality=70, optimize=True)
    with open(path, "wb") as f:
        f.write(buf.getvalue())
    return buf.tell()
