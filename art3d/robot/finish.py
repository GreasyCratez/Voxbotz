"""Develop work/*.npy (linear light, one file per light) into the finished PNGs. python finish.py [--tile]"""
import json
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

HERE = Path(__file__).resolve().parent
WORK = HERE / "work"
TILE = "--tile" in sys.argv
RW, RH = (540, 220) if TILE else (382, 504)
GAIN = {"mouth": 1.0, "eyes": 1.0, "bulb": 1.0}
BLOOM = {"mouth": .13, "eyes": .20, "bulb": .34}


def load(n):
    return np.load(WORK / (("tile_" if TILE else "") + n + ".npy")).astype(np.float64)


# Every light is confined to its box (x0, y0, x1, y1) and fades out before the edge, so the skin can paste a box from
# mouth/eyes/bulb.png over off.png and no seam shows. The two eye boxes meet in the middle of the face.
ZONE = {"mouth": (38, 238, 344, 364), "eyes": (46, 112, 336, 250), "bulb": (118, 0, 264, 111)}


def window(n, k):
    x0, y0, x1, y1 = ZONE[n]
    x, y = (np.arange(RW * k) // k), (np.arange(RH * k) // k)
    st = lambda v: np.clip(v, 0, 1) ** 2 * (3 - 2 * np.clip(v, 0, 1))
    wx = st((x - x0) / 14) * st((x1 - 1 - x) / 14)
    wy = (1 if y0 == 0 else st((y - y0) / 14)) * st((y1 - 1 - y) / 14)
    return (wy[:, None] * wx[None])[..., None]


def blur(a, s):
    from numpy.fft import irfft2, rfft2
    p = int(3 * s)
    q = np.pad(a, ((p, p), (p, p), (0, 0)))
    fy, fx = np.fft.fftfreq(q.shape[0])[:, None], np.fft.rfftfreq(q.shape[1])[None]
    k = np.exp(-2 * np.pi ** 2 * s * s * (fx * fx + fy * fy))
    r = irfft2(rfft2(q, axes=(0, 1)) * k[..., None], s=q.shape[:2], axes=(0, 1))
    return np.maximum(r[p:-p, p:-p], 0)


def develop(a):
    """Linear light to sRGB with a soft shoulder that keeps the hue of bright lamps."""
    m = a.max(2, keepdims=True)
    knee = .62
    t = np.where(m > knee, knee + (1 - knee) * (1 - np.exp(-(m - knee) / (1 - knee))), m)
    c = a * (t / np.maximum(m, 1e-9))
    hot = np.clip((m - 1.2) / 6, 0, 1) * .55                            # the hottest cores go pale
    c = c + (t * np.array([1, .80, .42]) - c) * hot * (a[..., :1] > 1.6 * a[..., 2:])       # warm lamps go to pale yellow
    s = np.where(c <= .0031308, 12.92 * c, 1.055 * np.maximum(c, 1e-9) ** (1 / 2.4) - .055)
    k = a.shape[0] // RH
    s = s.reshape(RH, k, RW, k, 3).mean((1, 3))                        # average after the curve: clean edges on hot highlights
    return s


off = load("scene")
k = off.shape[0] // RH
if not TILE:                                                           # the chest sinks into the dark at the foot of the picture
    y = (np.arange(off.shape[0]) + .5) / k
    f = np.clip((RH - y) / 34, 0, 1)
    FADE = (f * f * (3 - 2 * f))[:, None, None]
    ground = np.array([.00303, .00605, .00651])
else:
    FADE, ground = np.ones((off.shape[0], 1, 1)), 0
light = {}
for n in ("mouth", "eyes", "bulb"):
    if (WORK / (("tile_" if TILE else "") + n + ".npy")).exists():
        a = load(n) * GAIN[n]
        a = a + BLOOM[n] * (.6 * blur(np.minimum(a, 3), 3.0 * k * RH / 504 * (2 if TILE else 1)) + .4 * blur(np.minimum(a, 3), 10 * k * (.6 if TILE else 1)))
        light[n] = a * FADE * (1 if TILE else window(n, k))
off = off * FADE + ground * (1 - FADE)
rng = np.random.default_rng(1)
dither = rng.random((RH, RW, 1)) - .5                                  # the same grain in every picture


def save(a, name):
    im = Image.fromarray(np.clip(develop(a) * 255 + .5 + dither * .9, 0, 255).astype(np.uint8))
    im.save(HERE / name, optimize=True)
    return im


if TILE:
    save(off + sum(light.values()), "tile.png")
    sys.exit()
pics = {"off": save(off, "off.png")}
for n, a in light.items():
    pics[n] = save(off + a, n + ".png")

g = json.loads((WORK / "projected.json").read_text())


def r1(v):
    return {q: round(w, 1) for q, w in v.items()}


base = np.asarray(pics["off"]).astype(int)
geo = {"size": g["size"], "mouth": r1(g["mouth"]), "cols": [round(v, 2) for v in g["cols"]], "rows": [round(v, 2) for v in g["rows"]], "cell": {q: round(v, 2) for q, v in g["cell"].items()}}
zx = ZONE["eyes"]
for key, b in (("eye_l", (zx[0], zx[1], 191, zx[3])), ("eye_r", (191, zx[1], zx[2], zx[3])), ("bulb", ZONE["bulb"]), ("mouth_glow", ZONE["mouth"])):
    geo[key] = {"x": b[0], "y": b[1], "w": b[2] - b[0], "h": b[3] - b[1]}
    if key in g:
        geo[key + "_part"] = r1(g[key])                                # the lamp itself, without its glow
for n in light:                                                        # nothing may change outside the boxes
    d = np.abs(np.asarray(pics[n]).astype(int) - base).max(2)
    x0, y0, x1, y1 = ZONE[n]
    d[y0:y1, x0:x1] = 0
    assert d.max() == 0, (n, d.max())
(HERE / "geometry.json").write_text(json.dumps(geo, indent=1))

# checks: the boxes drawn on a copy, and what each light changes
c = pics["mouth"].resize((RW * 3, RH * 3), Image.LANCZOS)
d = ImageDraw.Draw(c)
S = 3
for key, col in (("mouth", "cyan"), ("eye_l", "lime"), ("eye_r", "lime"), ("bulb", "lime"), ("mouth_glow", "lime"), ("eye_l_part", "white"), ("eye_r_part", "white"), ("bulb_part", "white")):
    b = geo[key]
    d.rectangle([b["x"] * S, b["y"] * S, (b["x"] + b["w"]) * S, (b["y"] + b["h"]) * S], outline=col)
for cx in geo["cols"]:
    for cy in geo["rows"]:
        w, h = geo["cell"]["w"] / 2, geo["cell"]["h"] / 2
        d.rectangle([(cx - w) * S, (cy - h) * S, (cx + w) * S, (cy + h) * S], outline="cyan")
c.save(WORK / "check_boxes.png")
sheet = Image.new("RGB", (RW * 4 + 30, RH * 2 + 10), (60, 60, 60))
for i, n in enumerate(("off", "mouth", "eyes", "bulb")):
    if n in pics:
        sheet.paste(pics[n], (i * (RW + 10), 0))
        d = np.abs(np.asarray(pics[n]).astype(int) - base).max(2)
        sheet.paste(Image.fromarray(np.clip(d * 3, 0, 255).astype(np.uint8)), (i * (RW + 10), RH + 10))
        print(n, "changed pixels %.1f%%" % (100 * (d > 2).mean()), "max", d.max(), "mean", round(np.asarray(pics[n]).mean(), 1))
sheet.save(WORK / "check_sheet.png")
