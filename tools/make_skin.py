"""The skins of Voxbotz and Voxbotz Send: the live parts on top of the rendered instrument.

    python tools/make_skin.py build/params.json skins --preview docs/skin-preview
    python tools/make_skin.py "Voxbotz Send/build/params.json" "Voxbotz Send/skins" --preview docs/skin-preview --send

The pages are 3D plates baked once with Blender (tools/panel_paint.py, then tools/render_all.py -> tools/chassis/,
checked in); the robot, its open head and the microphone are 3D renders too (art3d/). This script needs only Pillow +
NumPy and writes skins/ (TUI.json, Q-Links.json, PNGs):

  knobs      the plate holds the knob; one film strip holds its engraved white pointer (handbook
             shared/knob_indent_line.py, copied into tools/)
  read-outs  the plate holds the dark glass; the live value is an amber Label on it
  VOX        the robot: sixteen columns of mouth lamps, two eyes and the lamp on its head (display parameters)
  SPEAK      a lamp beside each word, lit while that word is spoken
  BENT       the head, shut up or bent (follows Bend)
  SEND       the microphone: the cable is in the socket Send To chose, the lamp follows Send

Six function keys, every page in vertical Q-Link columns (top knob = top control); the page lists and the parameter
order come from tools/panel.py, every position from tools/panel_geom.py.
"""
import argparse, json, math, os, sys
from pathlib import Path
from PIL import Image, ImageDraw
here = Path(__file__).resolve().parent
sdk = Path(os.getenv("MPC_SDK", here.parents[2]))
sys.path.insert(0, str(sdk / "tools"))
from gen_ui import Obj, obj, entry, component_definition as comp, action, knob_filmstrip_data, overlay_component, \
    knob_overlay_data, dump_json
import art, panel, gc_mark                    # gc_mark: the Greasy.wtf mark is printed by panel_paint.py
import panel_geom as G
from knob_indent_line import indent_line_strip

ap = argparse.ArgumentParser()
ap.add_argument("params", type=Path); ap.add_argument("out", type=Path); ap.add_argument("--preview", type=Path, required=True); ap.add_argument("--send", action="store_true")
args = ap.parse_args()
for path in (args.out, args.preview):
    path.mkdir(parents=True, exist_ok=True)
P = json.loads(args.params.read_text())["params"]
FIRST = G.FIRST_SEND if args.send else 0            # the insert's parameters stand after the instrument's in G.PARAMS
Q = G.PARAMS[FIRST:] if args.send else panel.params
assert len(P) == len(Q) and all(p["name"] == q[1] for p, q in zip(P, Q)), "panel.py and the build disagree"
TABS = [("SEND", 0, 0)] if args.send else panel.TABS
ID = panel.ID
CHASSIS = here / "chassis"
PTR = json.loads((CHASSIS / "pointer.json").read_text())
PHOSPHOR = art.AMBER              # live values and the pictures of the choices
FOCUS = (255, 150, 60)           # a selected cell's outline
KNOB_BOX = 72                     # the pointer strip's frame: the whole knob is the drag area
POINTER_FRAMES = 101
VALUE_SIZE = 28
# what the previews show for the live pictures: the robot in the middle of a word
SHOW, SHOW_TEXT = {}, {}
if not args.send:
    SHOW = {ID["eyes"]: 0.9, ID["bulb"]: 0.0, ID["cursor"]: 5 / (panel.CURSOR - 1.0)}
    SHOW.update({ID["bar%d" % (n + 1)]: v / 6.0 for n, v in enumerate((2, 4, 6, 5, 4, 3, 5, 6, 5, 3, 2, 4, 3, 2, 1, 1))})


def handle(i): return "Parameter %d" % i
def rect(*v): return " ".join(str(int(round(x))) for x in v)
def argb(c): return "ff%02x%02x%02x" % tuple(c[:3])
def norm(i): return SHOW.get(i, P[i]["default"])


assets = {}
defs = {"knob overlay": overlay_component("KnobOverlay", knob_overlay_data(False), "ff191614")}
tabs, links, touch = [], [], []
ACTS = [action("Mouse Down", "Q-Link", "Data", ""), action("Double Click", "Show Overlay", "Data", "knob overlay"),
        action("Enter Pressed", "Show Overlay", "Data", "knob overlay")]


def asset(name, make):
    if name not in assets:
        assets[name] = make()
    return name


def frame_of(name, frames, v):
    im = assets[name]
    h = im.height // frames
    f = min(frames - 1, max(0, int(round(v * (frames - 1)))))
    return im.crop((0, f * h, im.width, (f + 1) * h))


def value_label(col, size, just="left"):
    return obj(("version", 1), ("textStyle", obj(("version", 1), ("font", obj(("version", 1), ("name", "Titillium Web"),
               ("style", "SemiBold"), ("height", float(size)))), ("colour", argb(col)),
               ("justification", just + " verticallyCentred"), ("case", "Original"))), ("type", "Value"), ("handleName", "Data"))


def focus(w, h, col):
    return entry("focus", "Focus", obj(("version", 1), ("backgroundColour", "10ffffff"), ("outlineColour", argb(col)),
                 ("backgroundInset", 1.), ("outlineThickness", 2.)), rect(0, 0, w, h), "No", "Show", "WhenFocussed")


def film(file, frames, animated=False):
    pairs = [("version", 2), ("imageType", "FilmStrip"), ("colour", "0"), ("image", file), ("numFrames", frames), ("handleName", "Data")]
    if animated:
        pairs.append(("animated", True))
    return Obj(pairs)


def picture(name, file, frames, i, x, y):
    """A film strip that shows a parameter (no touch)."""
    im = assets[file]
    w, h = im.width, im.height // frames
    kids.append(entry(name, "Image", film(file, frames), rect(x, y, w, h), "No", "Show", "Always", remap=[("Data", handle(i))]))
    fg.alpha_composite(frame_of(file, frames, norm(i)), (int(x), int(y)))


def loop(name, file, frames, x, y, tick=0):
    """A film strip that runs by itself. It still needs a valid handle to be drawn: parameter 0 is always there."""
    im = assets[file]
    w, h = im.width, im.height // frames
    kids.append(entry(name, "Image", film(file, frames, True), rect(x, y, w, h), "No", "Show", "Always", remap=[("Data", handle(0))]))
    fg.alpha_composite(im.crop((0, (tick % frames) * h, w, (tick % frames + 1) * h)), (int(x), int(y)))


def still(name, file, x, y):
    im = assets[file]
    kids.append(entry(name, "Image", obj(("version", 2), ("imageType", "Regular"), ("colour", "0"), ("image", file)),
                      rect(x, y, im.width, im.height), "No", "Show", "Always"))
    fg.alpha_composite(im, (int(x), int(y)))


def pointer_strip():
    """The cap's white line, turning in the plate's own tilt. One strip serves every knob: the camera is orthographic."""
    c = KNOB_BOX / 2.0
    return indent_line_strip(KNOB_BOX, POINTER_FRAMES, (c, c + PTR["dy"]), (PTR["rx"], 0), (0, -PTR["ry"]), sweep=G.SWEEP,
                             rho=(0.16, 0.95), width=0.19, depth=1.0, paint=(250, 250, 246))


def glow_window(q):
    """Nothing to add: the read-out's lit LCD is part of the rendered plate."""


def live_text(x, y, w, h, s, size, col):
    """Preview only: roughly what the MPC's own value label will show."""
    ImageDraw.Draw(fg).text((x, y + h / 2), s, font=art.font(int(round(size * .72)), "bold"), fill=col, anchor="lm")


def cell(i, q):
    """One knob with its live value: the whole cell selects its Q-Link column, the knob's own box turns it."""
    x0, y0, x1, y1 = q
    w, h = x1 - x0, y1 - y0
    p = G.parts(q)
    kx, ky = p["knob"]
    wx0, wy0, wx1, wy1 = p["window"]
    kind = G.ICONS.get(Q[i][0])
    file = asset("pointer.png", pointer_strip)
    text_w = wx1 - wx0 - 14 - (44 if kind else 0)
    key = "cell %d %d %d" % (w, h, text_w)
    if key not in defs:
        defs[key] = comp(ACTS, [focus(w, h, FOCUS),
                                entry("knob", "Knob", knob_filmstrip_data(file, POINTER_FRAMES),
                                      rect(kx - x0 - KNOB_BOX / 2, ky - y0 - KNOB_BOX / 2, KNOB_BOX, KNOB_BOX), "No", "Show", "Always"),
                                entry("value", "Label", value_label(PHOSPHOR, VALUE_SIZE), rect(wx0 - x0 + 9, wy0 - y0, text_w, wy1 - wy0),
                                      "No", "Show", "Always")], "00000000")
    kids.append(entry(P[i]["name"], key, obj(("version", 1), ("handleName", "Data")), rect(x0, y0, w, h), "Yes", "Hide", "Always",
                      remap=[("Data", handle(i))]))
    touch.append((len(tabs), P[i]["name"], x0, y0, w, h))
    glow_window(p["window"])
    live_text(wx0 + 9, wy0, text_w, wy1 - wy0, SHOW_TEXT.get(i, P[i]["display"]), VALUE_SIZE, PHOSPHOR)
    fg.alpha_composite(frame_of(file, POINTER_FRAMES, norm(i)), (int(kx - KNOB_BOX / 2), int(ky - KNOB_BOX / 2)))
    if kind:                                                    # a picture of the choice, at the right end of its read-out
        n = len(Q[i][7])
        file2 = asset("icon_%s.png" % kind, lambda: art.icons(kind, 38, PHOSPHOR))
        picture(P[i]["name"] + " icon", file2, n, i, wx1 - 42, wy0 + (wy1 - wy0 - 38) // 2)


# ---- page plumbing -------------------------------------------------------------------------------------------
def begin(name):
    global bg, fg, kids
    bg = Image.open(CHASSIS / ("plate_%s.png" % name.lower())).convert("RGBA")
    assert bg.size == (G.W, G.H)
    fg = Image.new("RGBA", bg.size)
    kids = []


def qmap(groups):
    q = {13 + c - 4 * r: v for c, col in enumerate(groups) for r, v in enumerate(col)}
    return Obj(("Q-Link %d" % n, q.get(n, -1)) for n in range(1, 17))


def finish(name, groups, boxes):
    num = len(tabs)
    _, key, sub = TABS[num]
    assert TABS[num][0] == name
    file = "page_%d.png" % num
    assets[file] = bg.convert("RGB")
    tabs.append(obj(("version", 1), ("tabName", name), ("fnKeyIndex", key), ("fnKeySubIndex", sub),
                    ("componentDefinition", comp([], kids, "ff19191c", bg_image=file)), ("qlinkBoundsData", boxes)))
    links.append(obj(("Tab", key + 1), ("SubTab", sub + 1), ("Bank Direction", "Column"), ("Q-Links", qmap(groups))))
    im = bg.copy(); im.alpha_composite(fg)
    im.convert("RGB").save(args.preview / ("%s%s.png" % ("" if args.send else "%d-" % (num + 1), name)))
    d = ImageDraw.Draw(im)
    for b in boxes:
        x, y, w, h = map(int, b.split())
        d.rounded_rectangle((x, y, x + w, y + h), 6, outline=(60, 200, 110), width=2)
    im.convert("RGB").save(args.preview / ("%s%s (Q-Link frames).png" % ("" if args.send else "%d-" % (num + 1), name)))


def word_lamps(cells):
    for n, (i, q) in enumerate(cells):
        file = asset("word_%d.png" % (n + 1), lambda: art.word_lamp(n + 1, panel.CURSOR))
        picture("lamp %d" % (n + 1), file, panel.CURSOR, ID["cursor"], q[2] - 34, q[1] + 23)


def robot():
    """Eyes first: their light overlaps the top of the mouth's frame, never its lamps."""
    gx, gy = G.LAMP_GLASS[:2]
    bg.alpha_composite(art.robot(), (gx, gy))
    for part, par, frames in (("eye_l", "eyes", panel.EYES), ("eye_r", "eyes", panel.EYES), ("bulb", "bulb", panel.EYES)):
        b = art.lamp_box(part)
        file = asset(part + ".png", lambda: art.lamp_strip("bulb" if part == "bulb" else "eyes", b, frames))
        picture(part, file, frames, ID[par], gx + b[0], gy + b[1])
    for n in range(16):
        b = art.mouth_box(n)
        file = asset("mouth_%d.png" % (n + 1), lambda: art.mouth_strip(n, panel.BARS))
        picture("mouth %d" % (n + 1), file, panel.BARS, ID["bar%d" % (n + 1)], gx + b[0], gy + b[1])


def with_words(name, im):
    """The caption is part of both pictures of a swapped pair."""
    d = ImageDraw.Draw(im)
    for n, line in enumerate(G.CAPTION[name]):
        d.text((im.width / 2, im.height - 50 + 29 * n), line, font=art.font(22, "medium"), fill=(214, 230, 218, 255), anchor="mm")
    return im


def page(name):
    begin(name)
    columns = [(cap, frame, [(i - FIRST, q) for i, q in col]) for cap, frame, col in G.columns(name)]
    gx, gy = G.WIDE_GLASS[:2]
    if name == "VOX":
        robot()
    if name == "BENT":
        picture("head", asset("head.png", lambda: art.strip([with_words(name, art.bent(k)) for k in (0, 1)])), 2, ID["bent"], gx, gy)
    if name == "SEND":
        picture("cable", asset("cable.png", lambda: art.strip([with_words(name, art.socket(k)) for k in (0, 1)])), 2, 3, gx, gy)
        b, dark = art.send_dark()
        picture("lamp", asset("lamp.png", lambda: art.strip([dark, Image.new("RGBA", dark.size)])), 2, 5, gx + b[0], gy + b[1])
    groups, boxes = [], []
    for caption, (fx0, fy0, fx1, fy1), col in columns:
        for i, q in col:
            cell(i, q)
        groups.append([i for i, _ in col])
        boxes.append(rect(fx0 + 3, G.ROW0 - 3, fx1 - fx0 - 6, G.PITCH * (len(col) - 1) + G.CELL_H + 6))
    if name == "SPEAK":
        word_lamps(columns[0][2] + columns[1][2])
    finish(name, groups, boxes)


for name in [t[0] for t in TABS]:
    page(name)
if not args.send:
    art.tile_art().save(args.params.parent / "tile_art.png")

# The 16 knobs in the MPC's Program mode: VOX's three columns, then what the sentence does.
PROGRAM_MODE = [["source", "speed", "shift", "hiss"], ["vocode", "choir", "talkbox", "compute"], ["ens", "dmix", "rmix", "volume"],
                ["trig", "slur", "freeze", "stutter"]]
if args.send:
    PROGRAM_MODE = [[0, 1, 2, 3], [4, 5]]

# ---- checks ---------------------------------------------------------------------------------------------------
for a in range(len(touch)):
    for b in range(a + 1, len(touch)):
        ta, na, ax, ay, aw, ah = touch[a]; tb, nb, bx, by, bw, bh = touch[b]
        if ta == tb and ax < bx + bw and bx < ax + aw and ay < by + bh and by < ay + ah:
            sys.exit("touch areas overlap on page %d: %s / %s" % (ta + 1, na, nb))
placed = {n for _, n, *_ in touch}
missing = [p[1] for p in (Q if args.send else Q[:panel.SOUND]) if p[1] not in placed]
assert not missing, "not on any page: %s" % missing
assert len(tabs) == len(TABS)

total = 0
for name, im in assets.items():
    im.save(args.out / name, optimize=True)
    if not name.startswith("page_"):
        total += im.width * im.height * 4
print("skin: %d images, film strips and pictures unpack to %.1f MB (pages %.1f MB)" %
      (len(assets), total / 1e6, len(tabs) * 1280 * 628 * 4 / 1e6))
strings = [obj(("key", handle(p["index"])), ("value", p["choices"])) for p in P if p["choices"] and panel.params[p["index"]][6] == "choice"]
info = obj(("version", 1), ("type", "CompleteDescription"))
tui = obj(("version", 1), ("componentDefinitions", obj(("version", 2), ("importFiles", []), ("localComponentDefinitions",
          [obj(("key", k), ("value", v)) for k, v in defs.items()]))), ("replacementStrings", strings), ("info", info), ("tabs", tabs))
q = obj(("version", 4), ("info", info), ("Screen Mode Q-Links", obj(("version", 4), ("map", links))),
        ("Program Mode Q-Links", qmap(PROGRAM_MODE if args.send else [[ID[k] for k in col] for col in PROGRAM_MODE])))
for fn, data in (("TUI", obj(("pageData", tui))), ("Q-Links", q)):
    (args.out / (fn + ".json")).write_text(dump_json(data) + "\n", encoding="utf8")
