"""panel_paint.py - the silk-screen print on Voxbotz's panel, one picture per page, drawn from code.

    python tools/panel_paint.py          writes tools/chassis/print_<page>.png (3 x screen pixels)

Dark ink on sea-green tin, like the toys of the 1950s: the Greasy.wtf mark and the wordmark in the header, a thin frame
with a dark header tab round every Q-Link column, a ring of scale marks round every knob, the names. One accent, the
red of the robot's ears. The BENT page is the same panel with the lights out. Original lettering; no maker's marks but
our own.
"""
import math
import os
import sys

from PIL import Image, ImageDraw, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import gc_mark  # noqa: E402
import panel  # noqa: E402
import panel_geom as G  # noqa: E402

S = 3
DAY = dict(PANEL=(186, 208, 194), INK=(18, 50, 50), HEAD=(16, 46, 46), SOFT=(34, 74, 72), RULE=(98, 136, 126), TICK=(24, 62, 60), TAB=(20, 58, 58),
           TABINK=(226, 242, 230), ACCENT=(196, 58, 38))
NIGHT = dict(PANEL=(26, 40, 41), INK=(222, 236, 222), HEAD=(236, 244, 232), SOFT=(176, 204, 192), RULE=(82, 112, 108), TICK=(206, 224, 210), TAB=(196, 58, 38),
             TABINK=(255, 244, 232), ACCENT=(255, 120, 72))
globals().update(DAY)


def dress(page):
    globals().update(NIGHT if page == "BENT" else DAY)


OUT = os.path.join(HERE, "chassis")


def font(size, kind="semi"):
    name = {"semi": "BarlowSemiCondensed-SemiBold.ttf", "medium": "BarlowSemiCondensed-Medium.ttf",
            "black": "TitilliumWeb-Black.ttf", "bold": "TitilliumWeb-Bold.ttf"}[kind]
    return ImageFont.truetype(os.path.join(HERE, "fonts", name), int(round(size * S)))


def text(d, x, y, s, size, fill=None, anchor="lm", track=0.0, kind="semi"):
    """Text at screen pixel x, y. Returns its width in screen pixels."""
    fill = fill or INK
    f = font(size, kind)
    if not track:
        d.text((x * S, y * S), s, font=f, fill=fill, anchor=anchor)
        return f.getlength(s) / S
    w = sum(f.getlength(c) for c in s) / S + track * (len(s) - 1)
    cx = x - w / 2.0 if anchor[0] == "m" else x - w if anchor[0] == "r" else x
    for c in s:
        d.text((cx * S, y * S), c, font=f, fill=fill, anchor="l" + anchor[1])
        cx += f.getlength(c) / S + track
    return w


def frame(d, box, title):
    """A thin rounded frame; its title sits in a red tab at the top left."""
    x0, y0, x1, y1 = box
    d.rounded_rectangle([x0 * S, y0 * S, x1 * S, y1 * S], radius=9 * S, outline=RULE, width=int(1.4 * S))
    f = font(19)
    w = sum(f.getlength(c) for c in title) / S + 1.8 * (len(title) - 1)
    d.rounded_rectangle([x0 * S, y0 * S, (x0 + w + 30) * S, (y0 + G.TAB_H) * S], radius=9 * S, fill=TAB)
    d.rectangle([x0 * S, (y0 + 12) * S, (x0 + 12) * S, (y0 + G.TAB_H) * S], fill=TAB)          # square where it meets the frame
    d.rectangle([(x0 + w + 18) * S, y0 * S, (x0 + w + 30) * S, (y0 + 12) * S], fill=TAB)
    text(d, x0 + 15, y0 + G.TAB_H / 2.0 - 0.5, title, 19, TABINK, "lm", 1.8)


def scale(d, x, y, bipolar, steps=0):
    """Scale marks round a knob: eleven (the ends and the middle longer), or one per choice of a short list."""
    r = G.KNOB[0] * G.PPU
    n = steps if 2 <= steps <= 9 else 11
    for i in range(n):
        a = math.radians(-G.SWEEP / 2 + G.SWEEP * i / (n - 1))
        major = i in (0, n - 1) or (n % 2 == 1 and i == n // 2) or steps
        r0, r1 = r + 5, r + (12 if major else 9.5)
        p = [(x + q * math.sin(a), y - q * math.cos(a)) for q in (r0, r1)]
        col = ACCENT if bipolar and n % 2 == 1 and i == n // 2 else TICK if major else RULE
        d.line([(p[0][0] * S, p[0][1] * S), (p[1][0] * S, p[1][1] * S)], fill=col, width=int((2.2 if major else 1.5) * S))


def wordmark(d, x, y, name="VOXBOTZ"):
    """VOXBOTZ: heavy, wide-set letters. Returns the right edge."""
    return x + text(d, x, y, name, 31, HEAD, "lm", 5.4, "black")


def header(im, d, page):
    gc_mark.stamp(im, 64 * S, int((G.HEADER_Y - 100 / gc_mark.ASPECT / 2) * S), 100 * S, HEAD)
    x = wordmark(d, 182, G.HEADER_Y - 1, "VOXBOTZ SEND" if page == "SEND" else "VOXBOTZ") + 22
    d.line([x * S, (G.HEADER_Y - 14) * S, x * S, (G.HEADER_Y + 14) * S], fill=RULE, width=int(1.4 * S))
    text(d, x + 20, G.HEADER_Y, G.SUBTITLE[page], 22, SOFT, "lm", 0.4, "medium")
    w = text(d, G.W - 74, G.HEADER_Y, page, 22, HEAD, "rm", 3.2)
    d.rounded_rectangle([(G.W - 74 - w - 30) * S, (G.HEADER_Y - 5) * S, (G.W - 74 - w - 14) * S, (G.HEADER_Y + 5) * S], radius=5 * S, fill=ACCENT)
    d.line([44 * S, 57 * S, (G.W - 44) * S, 57 * S], fill=RULE, width=int(1.2 * S))


def paint(page):
    dress(page)
    im = Image.new("RGB", (G.W * S, G.H * S), PANEL)
    d = ImageDraw.Draw(im)
    header(im, d, page)
    for caption, box, col in G.columns(page):
        frame(d, box, caption)
    if G.glass(page):
        frame(d, G.LAMP_FRAME if page == "VOX" else G.WIDE_FRAME, G.WINDOW_TITLE[page])
    for i, cell in G.cells(page):
        p = G.parts(cell)
        par = G.PARAMS[i]
        choices = len(par[7]) if par[6] == "choice" else 0
        scale(d, p["knob"][0], p["knob"][1], par[3] < 0, choices)
        text(d, p["name"][0], p["name"][1], G.short(i, page), 22, INK, "lm", 1.5)
    im.save(os.path.join(OUT, "print_%s.png" % page.lower().replace(" ", "")))


if __name__ == "__main__":
    os.makedirs(OUT, exist_ok=True)
    for page in G.PAGES + ["SEND"]:
        paint(page)
    print("print: %d pages" % (len(G.PAGES) + 1))
