"""Voxbotz talking head: a tin toy robot bust (Blender 5.x).

    blender -b -P robot.py -- [--draft] [--tile] [--only scene,mouth,eyes,bulb]
    python finish.py [--tile]          develops work/*.npy into the PNGs and checks them

One unit = 100 pixels of the finished 382 x 504 picture (on the plane of the face, y = 0). x to the right, y away from
us, z up; Z(py) turns a picture row into a height. Light is additive, so each light (studio, mouth, eyes, bulb) is
rendered on its own in linear light from one camera; finish.py adds them up. That makes the pictures pixel-aligned.
"""
import json
import math
import random
import sys
from pathlib import Path

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[2] / "GreasyCratez-Handbook" / "shared" / "gear3d"))
import bmesh  # noqa: E402
import bpy  # noqa: E402
import numpy as np  # noqa: E402
from bpy_extras.object_utils import world_to_camera_view  # noqa: E402
from mathutils import Matrix, Vector  # noqa: E402
import kit as K  # noqa: E402

ARGS = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
DRAFT, TILE = "--draft" in ARGS, "--tile" in ARGS
ONLY = ARGS[ARGS.index("--only") + 1].split(",") if "--only" in ARGS else ["scene", "mouth", "eyes", "bulb"]
W, H = 382, 504
WORK = HERE / "work"
random.seed(4)
K.reset()
scene = bpy.context.scene


def X(px):
    return (px - W / 2) / 100


def Z(py):
    return (H - py) / 100


# ---- materials -------------------------------------------------------------------------------------------------------------
SEA, CREAM, RED, TEAL = (170, 200, 188), (232, 224, 204), (176, 70, 54), (24, 58, 58)
AMBER, SOFTRED = (255, 170, 60), (235, 80, 50)
sea = K.enamel("sea", SEA, .27, .55, noise=.05, smudge=.12, dust=.0, bump=.0022, noise_scale=7.0)
red = K.enamel("red", RED, .27, .6, noise=.07, dust=0)
cream = K.enamel("cream", CREAM, .32, .4, noise=.04, dust=0)
chrome = K.chrome(.11)
satin = K.chrome(.24)
brass = K.mat("Brass", (232, 190, 116), .40, 1.0, smudge=.16)
dark = K.plastic("dark", (9, 13, 13), .55)
pit = K.plastic("pit", (4, 6, 6), .8)
rubber = K.plastic("rubber", (16, 20, 20), .6)
pupil = K.plastic("pupil", (4, 4, 5), .10, .8)
teal = K.enamel("teal", TEAL, .35, .4, dust=0)
clear = K.glass("thin", (246, 250, 248), thin=True)
GROUP = {"scene": [], "mouth": [], "eyes": [], "bulb": []}          # (material or lamp, strength)


def lit(name, body, colour, strength, group, rough=.25, mode=None):
    """A lens that can light up. mode 'cell': brighter in the middle of each cell; 'paint': the mesh carries its own brightness."""
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    N = K.Nodes(m)
    N.p.inputs["Base Color"].default_value = (*K.rgb(body), 1)
    N.p.inputs["Roughness"].default_value = rough
    N.p.inputs["Coat Weight"].default_value = .4
    N.p.inputs["Emission Strength"].default_value = 0
    c = K.rgb(colour)
    if mode == "cell":
        s = N.add("SeparateXYZ", {0: N.add("TexCoord").outputs["Object"]})
        u, v = N.math("DIVIDE", s.outputs[0], CELL[0] / 2), N.math("DIVIDE", s.outputs[2], CELL[1] / 2)
        d = N.math("ADD", N.math("POWER", N.math("ABSOLUTE", u), 2.4), N.math("POWER", N.math("ABSOLUTE", v), 2.4))
        f = N.math("SUBTRACT", 1.0, N.math("MULTIPLY", d, .30), clamp=True)
        N.put(N.p.inputs["Emission Color"], N.mix(1.0, c, N.add("CombineColor", {0: f, 1: f, 2: f}).outputs[0], "MULTIPLY"))
    elif mode == "paint":
        a = N.add("Attribute", attribute_name="glow").outputs["Color"]
        N.put(N.p.inputs["Emission Color"], N.mix(1.0, c, a, "MULTIPLY"))
    else:
        N.p.inputs["Emission Color"].default_value = (*c, 1)
    GROUP[group].append((m, strength))
    return m


def lamp(group, name, loc, aim, power, colour, w, h, spread=180, point=0.0):
    if point:
        d = bpy.data.lights.new(name, "POINT")
        d.shadow_soft_size = point
    else:
        d = bpy.data.lights.new(name, "AREA")
        d.shape, d.size, d.size_y, d.spread = "RECTANGLE", w, h, math.radians(spread)
    d.color = colour
    o = K.link(bpy.data.objects.new(name, d))
    o.location = loc
    if not point:
        o.rotation_euler = (Vector(aim) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
    o.visible_camera = False
    if group != "scene":
        o.visible_glossy = False
    GROUP[group].append((d, power))
    return o


# ---- shapes ----------------------------------------------------------------------------------------------------------------
def slab(x0, y0, x1, y1, r, z0, z1, m, bevel=.015, seg=4, n=16, name="Slab"):
    """A rounded rectangle seen from above, z0 to z1 high."""
    o = K.prism([K.rounded(x0, y0, x1, y1, r, n)], z0, z1, m, bevel, name, seg)       # x, z = plan; y = height
    K.place([o], Matrix(((1, 0, 0, 0), (0, 0, 1, 0), (0, 1, 0, 0), (0, 0, 0, 1))))
    o.data.transform(o.matrix_world)
    o.matrix_world = Matrix()
    bm = bmesh.new()
    bm.from_mesh(o.data)
    bpy.data.objects.remove(o)
    return K.solid(name, bm, m, 40, True)


def pillow(x0, y0, z0, x1, y1, z1, rv, rh, m, crown=0.0, seg=10, name="Pillow"):
    """A pressed tin box: upright edges rounded by rv, top and bottom by rh; crown lifts the middle of the top."""
    bm = bmesh.new()
    plan = [Vector((p[0], p[1])) for p in K.rounded(x0, y0, x1, y1, rv, 14)]
    n = len(plan)
    cen = [Vector((min(max(p.x, x0 + rv), x1 - rv), min(max(p.y, y0 + rv), y1 - rv))) for p in plan]
    rows = []
    for k in range(seg + 1):
        a = k / seg * math.pi / 2
        rows.append((rh * (1 - math.sin(a)), z0 + rh * (1 - math.cos(a))))
    rows = [(rh * (1 - math.sin(k / seg * math.pi / 2)), z0 + rh * (1 - math.cos(k / seg * math.pi / 2))) for k in range(seg + 1)]
    rows += [(rh * (1 - math.cos(k / seg * math.pi / 2)), z1 - rh * (1 - math.sin(k / seg * math.pi / 2))) for k in range(seg + 1)]
    loops = []
    for inset, z in rows:
        loops.append([bm.verts.new((*(c + (p - c) * max(0, (rv - inset) / rv)), z)) for p, c in zip(plan, cen)])
    for a, b in zip(loops, loops[1:]):
        for i in range(n):
            bm.faces.new((a[i], a[(i + 1) % n], b[(i + 1) % n], b[i]))
    bm.faces.new(loops[0])
    if crown:                                                          # a shallow dome closes the top
        last, mx, my = loops[-1], (x0 + x1) / 2, (y0 + y1) / 2
        for k in range(1, 9):
            t = k / 9
            row = [bm.verts.new((v.co.x + (mx - v.co.x) * t, v.co.y + (my - v.co.y) * t, z1 + crown * math.sin(t * math.pi / 2))) for v in loops[-1]]
            for i in range(n):
                bm.faces.new((last[i], last[(i + 1) % n], row[(i + 1) % n], row[i]))
            last = row
        bm.faces.new(last)
    else:
        bm.faces.new(loops[-1])
    return K.solid(name, bm, m, 35, True)


def recut(o, tools):
    for t in tools:
        K.cut(o, t)
    bm = bmesh.new()
    bm.from_mesh(o.data)
    m, name = o.data.materials[0], o.name
    bpy.data.objects.remove(o)
    return K.solid(name, bm, m, 32, True)


def arc(r, h, r0=0.0, n=14, h0=0.0, p=1.0):
    """Profile of a dome: from (r, h0) round to (r0, h0 + h)."""
    return [(r0 + (r - r0) * math.cos(k / n * math.pi / 2) ** p, h0 + h * math.sin(k / n * math.pi / 2)) for k in range(n + 1)]


def rivet(x, z, y=0.0, r=.036, m=None):
    K.turn([(r * 1.12, 0), (r * 1.08, .006), (r, .012), (r * .82, .024), (r * .45, .033), (0, .036)], m or satin, (x, y, z), seg=28, sharp=60, name="Rivet")


def coil(x, y, z0, z1, R, r, turns, m, name="Spring", R1=None):
    n = int(turns * 40)
    pts = []
    for k in range(n + 1):
        t = k / n
        q = R + ((R1 or R) - R) * t
        a = t * turns * K.TAU
        pts.append((x + q * math.cos(a), y + q * math.sin(a), z0 + (z1 - z0) * t))
    return K.tube(pts, r, m, smooth=False, name=name)


# ---- the head --------------------------------------------------------------------------------------------------------------
HX0, HX1, HTOP, HBOT, DEEP = X(41), X(341), Z(108), Z(376), 2.5
MOUTH = (X(65), Z(348), X(317), Z(252))                                # x0, z0, x1, z1 of the opening
EYE_X, EYE_Z, EYE_R = .70, Z(179), .47
COLS, ROWS = 16, 11
MW, MH = MOUTH[2] - MOUTH[0], MOUTH[3] - MOUTH[1]
PITCH = ((MW - .10) / COLS, (MH - .08) / ROWS)
CELL = (PITCH[0] - .030, PITCH[1] - .026)
DEPTH = .10                                                            # how far the cells sit behind the face

mx0, mz0, mx1, mz1 = MOUTH
head = pillow(HX0, 0, HBOT, HX1, DEEP, HTOP, .36, .30, sea, crown=.10, name="Head")
tools = [K.prism([K.rounded(mx0 - .02, mz0 - .02, mx1 + .02, mz1 + .02, .13)], -.3, .24, None, 0)]
for s in (-1, 1):
    tools.append(K.prism([K.circle(s * EYE_X, EYE_Z, .40, 96)], -.3, .28, None, 0))
head = recut(head, tools)

# the chrome seam that joins the two pressed halves, rivets above and below it
SEAM = Z(236)
slab(HX0 - .018, -.018, HX1 + .018, DEEP + .018, .375, SEAM - .022, SEAM + .022, chrome, .014, name="Seam")
for x, z in ((-1.34, Z(127)), (1.34, Z(127)), (-1.34, Z(222)), (1.34, Z(222)), (0, Z(127)), (0, Z(222)), (-1.34, Z(363)), (1.34, Z(363)), (-.67, Z(363)), (0, Z(363)), (.67, Z(363))):
    rivet(x, z)

# the mouth: chrome frame, dark recess, 16 x 11 cells
K.prism([K.rounded(mx0 - .095, mz0 - .095, mx1 + .095, mz1 + .095, .19), K.rounded(mx0, mz0, mx1, mz1, .10)], -.085, .03, chrome, .046, "Mouth frame", 9)
K.prism([K.rounded(mx0 - .015, mz0 - .015, mx1 + .015, mz1 + .015, .115), K.rounded(mx0 + .012, mz0 + .012, mx1 - .012, mz1 - .012, .09)], .0, .2, dark, .004, "Mouth wall")
K.box(mx0 - .05, .15, mz0 - .05, mx1 + .05, .2, mz1 + .05, pit, 0, name="Mouth back")
cx0, cz1 = (mx0 + mx1) / 2 - PITCH[0] * (COLS - 1) / 2, (mz0 + mz1) / 2 + PITCH[1] * (ROWS - 1) / 2
CELLS = []
for r in range(ROWS):
    t = (abs(r - ROWS // 2) / (ROWS // 2)) ** 1.35
    a, b = AMBER, SOFTRED
    col = tuple(a[k] + (b[k] - a[k]) * t for k in range(3))
    m_on = lit("LED row %d" % r, (58, 38, 26), col, 1.3, "mouth", .22, "cell")
    base = K.box(-CELL[0] / 2, DEPTH, -CELL[1] / 2, CELL[0] / 2, .16, CELL[1] / 2, m_on, .012, 3, "Cell")
    for c in range(COLS):
        o = base if c == 0 else K.link(base.copy())
        o.location = (cx0 + c * PITCH[0], 0, cz1 - r * PITCH[1])
        CELLS.append((r, c, o))
led_off = lit("LED dark", (58, 38, 26), AMBER, 0.0, "scene", .22)

# the eyes: stepped chrome bezel, ribbed amber lens, glossy pupil, a glass dome over it all, an enamel lid above
for s in (-1, 1):
    x, z = s * EYE_X, EYE_Z
    R = EYE_R
    K.turn([(R * 1.10, .0), (R * 1.10, .035), (R * 1.05, .055), (R, .06), (R * .985, .12), (R * .94, .155), (R * .87, .165), (R * .81, .145), (R * .79, .10), (R * .79, -.2)], chrome, (x, 0, z), seg=128, sharp=50, close=False, name="Bezel")
    bm = bmesh.new()
    glow = bm.verts.layers.float_color.new("glow")
    ribs, seg, rows = 28, 28 * 12, []
    RL = R * .80
    for q in np.linspace(.36, 1.0, 26):
        row = []
        for k in range(seg):
            a = k * K.TAU / seg
            w = .5 + .5 * math.cos(ribs * a)
            f = min(1, (q - .36) / .12) * min(1, (1.0 - q) / .08)
            v = bm.verts.new((x + RL * q * math.cos(a), -.045 * (1 - q * q) - .016 * w * f + .035, z + RL * q * math.sin(a)))
            e = (q - .36) / .64
            g = (1.0 - .80 * e ** .8) * (1 - .55 * f * (1 - w))
            v[glow] = (g, g * (1.12 - .42 * e), g * (1.2 - .9 * e), 1)
            row.append(v)
        rows.append(row)
    for a, b in zip(rows, rows[1:]):
        for k in range(seg):
            bm.faces.new((a[k], b[k], b[(k + 1) % seg], a[(k + 1) % seg]))
    lens = K.solid("Eye lens", bm, None, 80)
    if s < 0:
        eye_m = lit("Eye", (150, 84, 34), AMBER, 2.7, "eyes", .18, "paint")
    lens.data.materials.append(eye_m)
    K.turn([(RL * .43, -.06), (RL * .43, .05), (RL * .40, .066), (RL * .36, .055)], chrome, (x, 0, z), seg=64, close=False, name="Pupil ring")
    K.ball(x, -.02, z, RL * .37, pupil, (1, .55, 1), name="Pupil")
    K.ball(x, -.02, z, R * .80, clear, (1, .40, 1), 96, name="Dome")
    lamp("eyes", "Eye spill", (x, -.50, z + .06), None, 8.0, K.rgb(AMBER), 0, 0, point=.22)
    # the lid: a pressed brow over the glass, a little lower on the outside, which makes him look kind
    n, a0, a1 = 48, math.radians(12), math.radians(168)
    rm, hw = R * 1.13, R * .075
    ring = lambda q, a: (x + q * math.cos(a), z + q * math.sin(a))
    loop = [ring(rm + hw, a0 + (a1 - a0) * k / n) for k in range(n + 1)]
    ex, ez = ring(rm, a1)
    loop += [(ex + hw * math.cos(a1 + math.pi * k / 10), ez + hw * math.sin(a1 + math.pi * k / 10)) for k in range(1, 10)]
    loop += [ring(rm - hw, a1 - (a1 - a0) * k / n) for k in range(n + 1)]
    ex, ez = ring(rm, a0)
    loop += [(ex + hw * math.cos(a0 + math.pi + math.pi * k / 10), ez + hw * math.sin(a0 + math.pi + math.pi * k / 10)) for k in range(1, 10)]
    q = K.prism([loop], -.30, .02, sea, .030, "Lid", 6)
    K.place([q], Matrix.Translation((x, 0, z)) @ Matrix.Rotation(math.radians(9) * s, 4, "Y") @ Matrix.Translation((-x, 0, -z)))

# the ears: a knurled dial on each side
for s, ax in ((-1, "left"), (1, "right")):
    at = (s * (HX1 - .03), 1.0, Z(228))
    K.turn([(.50, 0), (.50, .06), (.47, .085), (.40, .09)], sea, at, ax, name="Ear plate")
    K.turn([(.40, .08), (.42, .095), (.42, .20), (.40, .22), (.34, .225)], chrome, at, ax, seg=36 * 10, flutes=36, depth=.055, sharp=60, name="Ear dial")
    K.turn([(.31, .20)] + arc(.31, .105, h0=.225), red, at, ax, sharp=50, name="Ear cap")

# the antenna
AY = .95
K.turn([(.46, -.03), (.46, .03), (.43, .055), (.36, .065)], chrome, (0, AY, HTOP + .03), "up", name="Crown ring")
K.turn([(.37, .05)] + arc(.37, .15, h0=.06), red, (0, AY, HTOP + .03), "up", sharp=60, name="Crown")
BULB = (0, AY, Z(26))
K.turn([(.085, .18), (.085, .225), (.06, .25), (.03, .255)], chrome, (0, AY, HTOP + .03), "up", seg=48, name="Antenna foot")
coil(0, AY, HTOP + .27, HTOP + .40, .052, .013, 5, chrome, "Antenna spring", .034)
K.tube([(0, AY, HTOP + .2), (0, AY, BULB[2] - .2)], .019, chrome, smooth=False, name="Rod")
K.turn([(.03, -.26), (.062, -.25), (.078, -.235), (.078, -.15), (.070, -.135), (.05, -.13)], brass, BULB, "up", seg=48, name="Bulb socket")
frost = lit("Bulb", (228, 190, 140), (255, 160, 40), 2.4, "bulb", .08)            # thin amber glass: clear in the middle, dense at the rim
N = K.Nodes(frost)
N.p.inputs["Coat Weight"].default_value = 1.0
N.put(N.p.inputs["Alpha"], N.add("MapRange", {0: N.add("LayerWeight", {"Blend": .42}).outputs["Facing"], 1: .05, 2: .85, 3: .26, 4: .92}).outputs[0])
K.turn([(.026, -.15), (.026, -.075), (.014, -.06)], cream, BULB, "up", seg=32, name="Stem")
K.ball(0, AY, BULB[2] - .008, .052, lit("Filament", (222, 128, 52), AMBER, 7.0, "bulb", .3), (1, 1, 1.15), name="Filament")
K.turn([(.060, -.145), (.066, -.128), (.098, -.108), (.130, -.070), (.147, -.025), (.150, .012), (.143, .055), (.122, .096), (.090, .125), (.047, .144), (0, .15)], frost, BULB, "up", seg=64, sharp=80, name="Bulb")
lamp("bulb", "Bulb light", (0, AY - .55, BULB[2] - .05), None, 5.0, K.rgb(AMBER), 0, 0, point=.16)

# ---- neck and chest ----------------------------------------------------------------------------------------------------------
NY = 1.05
CTOP = Z(420)
K.turn([(.50, 0), (.50, .035), (.62, .06), (.62, .11), (.58, .13)], chrome, (0, NY, HBOT - .085), "up", name="Neck top")
K.turn([(.36, -.1), (.36, .5)], rubber, (0, NY, CTOP - .02), "up", name="Neck core")
coil(0, NY, CTOP + .06, HBOT - .06, .50, .048, 4.0, chrome, "Neck spring")
K.turn([(.74, -.04), (.74, .02), (.70, .05), (.56, .06)], chrome, (0, NY, CTOP), "up", name="Neck base")
CHX = 1.44
chest = pillow(-CHX, .06, -2.0, CHX, 2.1, CTOP, .40, .22, sea, name="Chest")
slab(-CHX - .016, .044, CHX + .016, 2.116, .412, Z(441) - .018, Z(441) + .018, chrome, .012, name="Chest seam")
for s, ax in ((-1, "left"), (1, "right")):
    at = (s * (CHX - .04), 1.0, Z(476))
    K.turn([(.46, 0), (.46, .08), (.43, .11), (.36, .12)], chrome, at, ax, name="Shoulder ring")
    K.turn([(.40, .10)] + arc(.40, .235, h0=.13), red, at, ax, sharp=50, name="Shoulder")
FY = .06
# brass loudspeaker
sx, sz, sr = -.74, Z(473), .245
K.turn([(sr * 1.12, 0), (sr * 1.12, .03), (sr * 1.06, .05), (sr * .98, .05), (sr * .96, .02)], brass, (sx, FY, sz), seg=96, close=False, name="Speaker ring")
holes, p = [], .058
for j in range(-6, 7):
    for i in range(-6, 7):
        hx, hz = (i + (j % 2) / 2) * p, j * p * .866
        if math.hypot(hx, hz) < sr * .88:
            holes.append(K.circle(sx + hx, sz + hz, .0185, 14))
K.prism([K.circle(sx, sz, sr * 1.0, 96)] + holes, FY - .03, FY - .012, brass, .003, "Speaker mesh", 2)
K.prism([K.circle(sx, sz, sr * 1.0, 64)], FY - .008, FY - .002, pit, 0, "Speaker pit")
# the gauge
gx, gz, gr = .74, Z(473), .245
K.turn([(gr * 1.12, 0), (gr * 1.12, .04), (gr * 1.06, .07), (gr * .97, .07), (gr * .94, .02)], chrome, (gx, FY, gz), seg=96, close=False, name="Gauge ring")
K.prism([K.circle(gx, gz, gr * .97, 64)], FY - .02, FY - .005, cream, 0, "Gauge face")
ink, needle = K.ink("teal", TEAL), K.ink("needle", RED)
for k in range(9):
    a = math.radians(-60 + 15 * k)
    q = K.box(-.0065, FY - .0225, gr * (.66 if k % 2 else .60), .0065, FY - .019, gr * .82, ink if k < 7 else needle, 0, name="Tick")
    K.place([q], Matrix.Translation((gx, 0, gz - .05)) @ Matrix.Rotation(a, 4, "Y"))
q = K.box(-.009, FY - .034, -.05, .009, FY - .026, gr * .80, needle, .002, name="Needle")
K.place([q], Matrix.Translation((gx, 0, gz - .05)) @ Matrix.Rotation(math.radians(-24), 4, "Y"))
K.turn([(.035, .02), (.035, .045), (0, .05)], ink, (gx, FY, gz - .05), seg=32, name="Needle hub")
K.ball(gx, FY - .03, gz, gr * .97, clear, (1, .22, 1), 64, name="Gauge glass")
# three small studs between them
for k, m in enumerate((cream, red, cream)):
    x = (k - 1) * .27
    K.turn([(.092, 0), (.092, .02), (.078, .035)], chrome, (x, FY, sz), seg=48, close=False, name="Stud ring")
    K.turn([(.072, .0), (.072, .05), (.058, .075), (.03, .086), (0, .088)], m, (x, FY, sz), seg=48, sharp=60, name="Stud")
for x in (-1.22, 1.22):
    rivet(x, Z(429), FY, .026)

# ---- the studio ---------------------------------------------------------------------------------------------------------------
C = Vector((0, .6, Z(230)))
lamp("scene", "Key", (-6.0, -8.5, 9.0), C, 1180, (1.0, .955, .89), 4.6, 4.6)
lamp("scene", "Fill", (7.5, -9.0, 3.2), C, 230, (.84, .93, 1.0), 5, 6)
lamp("scene", "Rim right", (5.4, 4.6, 5.2), C, 330, (1.0, .84, .64), 1.0, 6)
lamp("scene", "Rim left", (-5.6, 4.4, 4.2), C, 260, (.74, .93, 1.0), 1.0, 6)
lamp("scene", "Top", (0, 1.6, 9.5), C, 240, (1.0, .97, .93), 5, 1.4)
for name, loc, p, w, h in (("Card front", (0, -15, 7.5), 520, 11, 5), ("Card left", (-9, -7, 2.6), 150, 1.6, 9), ("Card right", (9, -7, 2.6), 90, 1.2, 9)):
    lamp("scene", name, loc, C, p, (1.0, .98, .95), w, h).visible_diffuse = False       # only the metal and the glass see these
K.world(.42)
GROUP["scene"].append((scene.world.node_tree.nodes["Background"], .42))
# the backdrop: very dark teal with a soft pool of light behind the head; only the camera sees it
BACK = 7.0
b = bpy.data.materials.new("Backdrop")
b.use_nodes = True
N = K.Nodes(b)
s = N.add("SeparateXYZ", {0: N.add("TexCoord").outputs["Object"]})
u = N.math("DIVIDE", s.outputs[0], 3.6)
v = N.math("DIVIDE", N.math("SUBTRACT", s.outputs[2], 3.1), 3.6)
g = N.math("EXPONENT", N.math("MULTIPLY", N.math("ADD", N.math("MULTIPLY", u, u), N.math("MULTIPLY", v, v)), -2.2))
e = N.add("Emission", {"Color": N.mix(g, K.rgb((10, 18, 19)), K.rgb((40, 68, 67)))})
N.put(N.t.nodes["Material Output"].inputs[0], e.outputs[0])
GROUP["scene"].append((e, 1.0))
bd = K.box(-30, BACK, -20, 30, BACK + .1, 25, b, 0, name="Backdrop")
bd.visible_diffuse = bd.visible_glossy = bd.visible_transmission = bd.visible_shadow = False

# ---- the camera: strictly frontal, the lens shifted instead of tilted, so the mouth stays a true grid ------------------------------
DIST, EYE_LINE = 17.0, 3.05
RW, RH = (540, 220) if TILE else (W, H)
SCALE = 100.0 if not TILE else 100.0 * .485                             # pixels per unit on the face
ORIGIN = (W / 2, H) if not TILE else (447, 220 + 24)                   # where (0, 0) lands, in pixels
cam = K.link(bpy.data.objects.new("Camera", bpy.data.cameras.new("Camera")))
cam.location, cam.rotation_euler = (0, -DIST, EYE_LINE), (math.pi / 2, 0, 0)
cd = cam.data
big = max(RW, RH)
cd.sensor_fit, cd.sensor_width, cd.clip_end = "AUTO", 36, 200
cd.lens = 36 * DIST * SCALE / big
cd.shift_x = (RW / 2 - ORIGIN[0]) / big
cd.shift_y = (ORIGIN[1] - EYE_LINE * SCALE - RH / 2) / big * 1.0
scene.camera = cam
SS = (2 if DRAFT else 3) if not TILE else 4
scene.render.resolution_x, scene.render.resolution_y, scene.render.resolution_percentage = RW * SS, RH * SS, 100
K.gpu(scene, 48 if DRAFT else 384)
scene.cycles.use_denoising = True
scene.cycles.max_bounces, scene.cycles.transparent_max_bounces = 10, 16
scene.cycles.sample_clamp_indirect = 6
scene.view_settings.view_transform, scene.view_settings.look, scene.view_settings.exposure = "Standard", "None", 0
scene.render.image_settings.file_format = "OPEN_EXR"
scene.render.image_settings.color_mode = "RGB"
scene.render.image_settings.color_depth = "32"
bpy.context.view_layer.update()


def at(p):
    q = world_to_camera_view(scene, cam, Vector(p))
    return q.x * RW, (1 - q.y) * RH


def boxed(x0, z0, x1, z1, y):
    a, c = at((x0, y, z1)), at((x1, y, z0))
    return {"x": a[0], "y": a[1], "w": c[0] - a[0], "h": c[1] - a[1]}


if not TILE:
    geo = {"size": [W, H], "mouth": boxed(*MOUTH, -.04),
           "cols": [at((cx0 + c * PITCH[0], DEPTH, 1))[0] for c in range(COLS)],
           "rows": [at((0, DEPTH, cz1 - r * PITCH[1]))[1] for r in range(ROWS)],
           "cell": {k: v for k, v in boxed(0, 0, *CELL, DEPTH).items() if k in "wh"},
           "eye_l": boxed(-EYE_X - EYE_R, EYE_Z - EYE_R, -EYE_X + EYE_R, EYE_Z + EYE_R, -.1),
           "eye_r": boxed(EYE_X - EYE_R, EYE_Z - EYE_R, EYE_X + EYE_R, EYE_Z + EYE_R, -.1),
           "bulb": boxed(-.15, BULB[2] - .15, .15, BULB[2] + .15, AY)}
    (WORK / "projected.json").write_text(json.dumps(geo, indent=1))
else:                                                                  # half lit: a word being spoken
    level = [1, 2, 3, 4, 5, 4, 3, 4, 5, 5, 4, 2, 3, 2, 1, 1]
    for r, c, o in CELLS:
        if abs(r - ROWS // 2) >= level[c]:
            o.data = o.data.copy()
            o.data.materials.clear()
            o.data.materials.append(led_off)


def strength(x, v):
    if isinstance(x, bpy.types.Material):
        x.node_tree.nodes["Principled BSDF"].inputs["Emission Strength"].default_value = v
    elif isinstance(x, bpy.types.Light):
        x.energy = v
    else:
        x.inputs["Strength"].default_value = v


for name in ONLY:
    for g, items in GROUP.items():
        for x, v in items:
            strength(x, v if g == name else 0.0)
    for o in bpy.data.objects:                                          # lamps that are off need no samples
        if o.type == "LIGHT":
            o.hide_render = o.data.energy == 0
    bd.hide_render = False
    f = WORK / (("tile_" if TILE else "") + name + ".exr")
    scene.render.filepath = str(f)
    bpy.ops.render.render(write_still=True)
    im = bpy.data.images.load(str(f))
    im.colorspace_settings.name = "Non-Color"
    a = np.empty(RW * SS * RH * SS * im.channels, np.float32)
    im.pixels.foreach_get(a)
    np.save(f.with_suffix(".npy"), a.reshape(RH * SS, RW * SS, im.channels)[::-1, :, :3])
    print("DONE", name, flush=True)
