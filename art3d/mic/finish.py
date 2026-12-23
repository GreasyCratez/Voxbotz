"""Turn the linear renders in work/ into the four pictures: on = off + glow, a soft halo, sRGB, 556 x 504."""
import json
import sys
from pathlib import Path

import numpy as np
from PIL import Image
from scipy.ndimage import gaussian_filter, zoom

HERE = Path(__file__).resolve().parent
W, H = 556, 504
EXPOSURE = .84


def load(n):
    a = np.load(HERE / "work" / (n + ".npy")).astype(np.float64)
    k = a.shape[1] // W
    a = np.minimum(a, 6.0)
    y, x = np.mgrid[0:H, 0:W]                                  # the light falls off towards the corners and the text strip
    e = np.hypot((x - 275) / 400, (y - 215) / 330)
    dim = (1 - .62 * np.clip((e - .45) / .75, 0, 1) ** 1.3) if "off" in n else np.ones((H, W))
    a = a.reshape(H, k, W, k, 3).mean((1, 3)) * EXPOSURE * dim[..., None]
    if "off" in n:                                             # the paint a little quieter; the lamps keep their colour
        a = a.mean(2, keepdims=True) * .16 + a * .84
    return a


def shoulder(x, knee=.72):
    """Highlights roll off instead of clipping."""
    top = x.max(2, keepdims=True)
    y = np.where(top > knee, knee + (1 - knee) * (1 - np.exp(-(top - knee) / (1 - knee))), top)
    keep = x * y / np.maximum(top, 1e-9)                       # half: the colour of the light stays
    each = np.where(x > knee, knee + (1 - knee) * (1 - np.exp(-(np.maximum(x, knee) - knee) / (1 - knee))), x)
    return .5 * keep + .5 * each                               # half: hot spots go pale, as on film


def srgb(x):
    x = np.clip(shoulder(x), 0, 1)
    return np.where(x <= .0031308, 12.92 * x, 1.055 * x ** (1 / 2.4) - .055) * 255


def save(a, n):
    g = np.random.default_rng(3).random(a.shape[:2])[..., None] - .5     # the same half-bit dither in every picture: no banding
    Image.fromarray(np.clip(srgb(a) + g + .5, 0, 255).astype(np.uint8)).save(HERE / (n + ".png"), optimize=True)


def halo(g):
    return g + .055 * gaussian_filter(g, (5, 5, 0)) + .05 * gaussian_filter(g, (16, 16, 0)) + .035 * gaussian_filter(g, (44, 44, 0))


def main():
    v = load("voice_off")
    s = load("synth_off")
    # outside the two cables both pictures show the same thing: take it from one of them, so nothing shimmers
    d = np.abs(srgb(v) - srgb(s)).max(2)
    m = np.clip((gaussian_filter((gaussian_filter(d, .8) > 1.3).astype(float), 3) - .08) * 6, 0, 1)[..., None]
    s = v * (1 - m) + s * m
    for n, off in (("voice", v), ("synth", s)):
        save(off, n + "_off")
        try:
            save(off + halo(load(n + "_glow")), n + "_on")
        except FileNotFoundError:
            pass


if __name__ == "__main__":
    main()
