"""work/<state>.exr -> stock.png, bent.png (556 x 504): shrink, a little halo round the lights, a soft shoulder. Same for both states."""
import sys
from pathlib import Path

import bpy
import numpy as np

HERE = Path(__file__).resolve().parent
DRAFT = "--draft" in sys.argv
W, H = 556, 504


def blur(a, s):
    r = int(s * 3) + 1
    k = np.exp(-.5 * (np.arange(-r, r + 1) / s) ** 2)
    k /= k.sum()
    for ax in (0, 1):
        p = [(0, 0)] * 3
        p[ax] = (r, r)
        q = np.pad(a, p, mode="edge")
        a = sum(w * np.take(q, np.arange(a.shape[ax]) + i, axis=ax) for i, w in enumerate(k))
    return a


def save(path, a):
    H, W = a.shape[:2]
    im = bpy.data.images.new(path.name, W, H, alpha=False)
    im.colorspace_settings.name = "sRGB"
    im.pixels.foreach_set(np.dstack([a, np.ones((H, W))]).astype(np.float32).ravel())
    im.filepath_raw, im.file_format = str(path), "PNG"
    im.save()


for name in ("stock", "bent"):
    f = HERE / "work" / (name + ("_draft" if DRAFT else "") + ".exr")
    if not f.exists():
        continue
    im = bpy.data.images.load(str(f))
    w, h = im.size
    a = np.empty(w * h * 4, np.float32)
    im.pixels.foreach_get(a)
    a = a.reshape(h, w, 4)[..., :3].astype(np.float64)
    if True:                                                         # a big one to look into the corners
        save(HERE / ("work/big_" + name + ".png"), np.clip(np.maximum(a, 0) ** (1 / 2.2), 0, 1))
    k = w // W
    a = np.minimum(a, 12.0).reshape(H, k, W, k, 3).mean(axis=(1, 3))
    hot = np.maximum(a - .85, 0)
    hot = np.minimum(hot, 5.0)
    a = a + .12 * blur(hot, 2.0) + .10 * blur(hot, 7.0) + .08 * blur(hot, 20.0)
    a = np.where(a > .7, .7 + .3 * (1 - np.exp(-(a - .7) / .55)), a)      # shoulder: lights roll off, they do not clip
    s = np.where(a <= .0031308, a * 12.92, 1.055 * np.maximum(a, 1e-9) ** (1 / 2.4) - .055)
    save(HERE / (("work/draft_" if DRAFT else "") + name + ".png"), np.clip(s, 0, 1))
