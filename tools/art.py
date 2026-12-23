"""The live pictures of Voxbotz: cut out of the 3D renders in art3d/ (Blender, see the scripts there), never drawn over.

  mouth_strip(k)   one of the sixteen lamp columns of the robot's mouth: frame n lights n rows out from the middle
  eyes_strips()    the two eyes, dark to bright        bulb_strip()   the lamp on its head (a track is coming in)
  word_lamp()      the little lamp beside each word    icons()        pictures of the Motion shapes
  bent_strip()     the open head: Stock, Bent          send pictures  which socket the cable is in, and the lamp
"""
import json
import math
from functools import lru_cache
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

HERE = Path(__file__).resolve().parent
ART = HERE.parent / "art3d"
AMBER = (255, 184, 72)


@lru_cache(None)
def font(size, kind="semi"):
    name = {"semi": "BarlowSemiCondensed-SemiBold.ttf", "medium": "BarlowSemiCondensed-Medium.ttf",
            "black": "TitilliumWeb-Black.ttf", "bold": "TitilliumWeb-Bold.ttf"}[kind]
    return ImageFont.truetype(str(HERE / "fonts" / name), size)


def strip(frames):
    w, h = frames[0].size
    im = Image.new("RGBA", (w, h * len(frames)))
    for i, f in enumerate(frames):
        im.paste(f, (0, i * h))
    return im


@lru_cache(None)
def load(name):
    return np.asarray(Image.open(ART / name).convert("RGB"), np.float32)


@lru_cache(None)
def geometry(which):
    return json.loads((ART / which / "geometry.json").read_text())


def picture(a):
    return Image.fromarray(np.clip(a + 0.5, 0, 255).astype(np.uint8)).convert("RGBA")


def robot():
    return picture(load("robot/off.png"))


def mouth_box(k):
    """Column k's own slice of the mouth: from half way to its neighbour on the left to half way on the right."""
    g = geometry("robot"); c = g["cols"]; pitch = (c[-1] - c[0]) / 15
    x = [round(c[0] + pitch * (j - 0.5)) for j in range(17)]
    y0, y1 = round(g["rows"][0] - 6), round(g["rows"][-1] + 6)
    return x[k], y0, x[k + 1], y1


def mouth_strip(k, frames):
    x0, y0, x1, y1 = mouth_box(k)
    off, on = load("robot/off.png")[y0:y1, x0:x1], load("robot/mouth.png")[y0:y1, x0:x1]
    rows = geometry("robot")["rows"]; pitch = (rows[-1] - rows[0]) / 10
    y = np.arange(y0, y1)[:, None] + 0.5
    out = []
    for n in range(frames):
        reach = (n - 0.5) * pitch                                         # n rows either side of the middle one (0 = dark)
        m = np.clip((reach - np.abs(y - rows[5])) / 2.0 + 0.5, 0, 1) if n else np.zeros_like(y)
        out.append(picture(off + (on - off) * m[..., None]))
    return strip(out)


def lamp_strip(name, box, frames, gamma=1.0):
    x0, y0, x1, y1 = box
    off, on = load("robot/off.png")[y0:y1, x0:x1], load("robot/%s.png" % name)[y0:y1, x0:x1]
    return strip([picture(off + (on - off) * (n / (frames - 1.0)) ** gamma) for n in range(frames)])


def lamp_box(part):
    b = geometry("robot")[part]
    return b["x"], b["y"], b["x"] + b["w"], b["y"] + b["h"]


def word_lamp(slot, frames, size=26):
    """A small red-amber lamp in a chrome ring: lit in frame `slot` only."""
    s = 6
    def one(lit):
        im = Image.new("RGBA", (size * s, size * s))
        c = size * s / 2
        d = ImageDraw.Draw(im)
        if lit:
            halo = Image.new("RGBA", im.size)
            ImageDraw.Draw(halo).ellipse([c - 11 * s, c - 11 * s, c + 11 * s, c + 11 * s], fill=(255, 140, 40, 190))
            im.alpha_composite(halo.filter(ImageFilter.GaussianBlur(2.2 * s)))
        for r, col in ((8.2, (60, 74, 74)), (7.6, (226, 234, 232)), (6.4, (92, 104, 104)), (5.6, (255, 150, 44) if lit else (92, 34, 22))):
            d.ellipse([c - r * s, c - r * s, c + r * s, c + r * s], fill=col + (255,))
        glint = Image.new("RGBA", im.size)
        ImageDraw.Draw(glint).ellipse([c - 3.6 * s, c - 4.2 * s, c + 0.6 * s, c - 0.8 * s], fill=(255, 244, 206, 255 if lit else 120))
        im.alpha_composite(glint.filter(ImageFilter.GaussianBlur(0.6 * s)))
        return im.resize((size, size), Image.LANCZOS)
    dark, lit = one(False), one(True)
    return strip([lit if n == slot else dark for n in range(frames)])


def shade_foot(im, top):
    """The words at the foot of a wide picture stand on this: the floor goes a little darker."""
    a = np.asarray(im.convert("RGB"), np.float32)
    y = np.arange(a.shape[0])[:, None, None]
    return picture(a * (1 - 0.72 * np.clip((y - top) / 26.0, 0, 1)))


def bent(on):
    return shade_foot(picture(load("skull/%s.png" % ("bent" if on else "stock"))), 432)


def socket(synth):
    return shade_foot(picture(load("mic/%s_on.png" % ("synth" if synth else "voice"))), 436)


def send_dark():
    """Send off: the picture without its lamp and grille light, see-through where the cable is, so that it fits over
    either socket. Returns (box, image)."""
    v0, v1, s0, s1 = (load("mic/%s.png" % n) for n in ("voice_off", "voice_on", "synth_off", "synth_on"))
    lit = np.maximum(np.abs(v1 - v0), np.abs(s1 - s0)).max(axis=2) > 1.5
    cable = np.abs(v0 - s0).max(axis=2) > 6
    soft = lambda m, r: np.asarray(Image.fromarray((m * 255).astype(np.uint8)).filter(ImageFilter.MaxFilter(5)).filter(ImageFilter.GaussianBlur(r)), np.float32) / 255
    y = np.arange(504)[:, None]
    alpha = np.clip(3 * soft(lit, 2), 0, 1) * (1 - np.clip(2 * soft(cable, 2), 0, 1)) * (y < 430)
    ys, xs = np.where(alpha > 0.01)
    b = (int(xs.min()), int(ys.min()), int(xs.max()) + 1, int(ys.max()) + 1)
    im = np.dstack([0.5 * (v0 + s0), 255 * alpha])
    im[alpha <= 0.01] = 0
    return b, Image.fromarray(np.clip(im, 0, 255).astype(np.uint8), "RGBA").crop(b)


# ---- the pictures of the choices ----------------------------------------------------------------------------------------
def _rand(i):
    x = math.sin(i * 127.1 + 3.7) * 43758.5453
    return 2 * (x - math.floor(x)) - 1


def curve_icon(ys, size, colour, steps=False):
    s = 4
    im = Image.new("RGBA", (size * s, size * s))
    d = ImageDraw.Draw(im)
    n = len(ys)
    lo, hi = min(min(ys), 0), max(max(ys), 1e-6)
    pad = 8 * s
    pts = [(pad + i * (size * s - 2 * pad) / (n - 1), size * s - pad - (y - lo) / (hi - lo) * (size * s - 2 * pad)) for i, y in enumerate(ys)]
    if steps:
        pts = [q for a, b in zip(pts, pts[1:]) for q in (a, (b[0], a[1]))] + [pts[-1]]
    d.line(pts, fill=colour + (255,), width=int(2.2 * s), joint="curve")
    return im.resize((size, size), Image.Resampling.LANCZOS)


def icons(kind, size, colour):
    """A film strip of pictures, one per choice of the parameter `kind`."""
    f = []
    m = 64
    if kind == "lshape":
        tri = lambda p: 4 * p if p < 0.25 else 2 - 4 * p if p < 0.75 else 4 * p - 4
        f = [curve_icon([math.sin(2 * math.pi * i / m) for i in range(m + 1)], size, colour),
             curve_icon([tri(i / m) for i in range(m + 1)], size, colour),
             curve_icon([1 - 2 * ((2 * i / m) % 1) for i in range(m + 1)], size, colour),
             curve_icon([1.0 if (2 * i / m) % 1 < 0.5 else -1.0 for i in range(m + 1)], size, colour),
             curve_icon([_rand(k + 3) for k in range(7)], size, colour, steps=True),
             curve_icon([sum(math.sin(2 * math.pi * (a * i / m + b)) * c for a, b, c in ((1, .1, .6), (2.3, .4, .3), (3.7, .7, .2))) for i in range(m + 1)], size, colour)]
    return strip(f)


def tile_art():
    """The Sounds mode tile's background: the robot, its mouth and eyes lit, on the right; room for the name on the left."""
    return Image.open(ART / "robot/tile.png").convert("RGB")
