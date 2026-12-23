"""The BENT page picture: the tin robot with its skull hinged open. All original geometry, modelled here.

    blender -b -P skull.py -- --state stock|bent [--draft]      -> work/<state>.exr  (work/<state>_draft.exr)
    blender -b -P finish.py -- [--draft]                        -> stock.png, bent.png (556 x 504)

Head space: x right, y away from us (the face is y = 0), z up; the head is 4 wide, the brow (where the cap opens) is at RIM.
Both states build exactly the same scene; only emission and the lamps inside differ, and the spark is shown in `bent`.
"""
import math
import random
import sys
from pathlib import Path

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[2] / "GreasyCratez-Handbook" / "shared" / "gear3d"))
import bmesh  # noqa: E402
import bpy  # noqa: E402
import kit as K  # noqa: E402
from mathutils import Matrix, Vector  # noqa: E402

ARGS = K.ARGS
DRAFT = "--draft" in ARGS
BENT = ARGS[ARGS.index("--state") + 1] == "bent"
TAU, pi, cos, sin, rad = math.tau, math.pi, math.cos, math.sin, math.radians
K.reset()
R = random.Random(11)
random.seed(4)

W, D, RIM = 2.0, 2.7, 2.78          # half width, depth, height of the brow
CAP, LID = .80, 55                  # height of the skull cap, how far it is open (degrees)
YAW, PITCH = 17, 9
AMBER, RED = (255, 170, 60), (235, 80, 50)


def pick(stock, bent):
    return bent if BENT else stock


# ---- materials
WORN = (138, 132, 122)
sea = K.enamel("sea-foam", (158, 192, 178), .27, .55, wear=(WORN, .42), noise=.10, dust=.10)
inner = K.enamel("primer", (196, 184, 160), .55, .0, noise=.22, dust=.12)
brick = K.enamel("brick", (168, 62, 47), .30, .5, wear=(WORN, .3))
cream = K.enamel("cream", (226, 216, 192), .32, .4)
chrome, chrome2 = K.chrome(.07), K.chrome(.17)
steel = K.nickel()
brass = K.mat("Brass", (196, 158, 88), .24, 1.0, smudge=.16)
tin = K.mat("Tin", (170, 172, 170), .34, 1.0, smudge=.22, bump=.004, noise_scale=16)
black = K.plastic("chip", (17, 18, 19), .42)
dark = K.plastic("dark", (5, 7, 7), .7)
board = K.mat("Board", (16, 84, 80), .50, spec=.25, noise=.12)
trace = K.mat("Trace", (92, 160, 140), .45)
solder = K.mat("Solder", (190, 192, 194), .25, 1.0)
glue = K.mat("Hot glue", (236, 226, 196), .16, coat=.5, sss=.9)
glue.node_tree.nodes["Principled BSDF"].inputs["Subsurface Radius"].default_value = (.16, .12, .07)


# ---- shapes the kit does not have
def footprint(w, d, r, z, cy=D / 2, n=10):
    """Rounded rectangle seen from above, w and d are half sizes."""
    return [Vector((x, y, z)) for x, y in K.rounded(-w, cy - d, w, cy + d, r, n)]


def loft(loops, m, name="Loft", cap0=False, cap1=False, close=False):
    bm = bmesh.new()
    rows = [[bm.verts.new(v) for v in l] for l in loops]
    pairs = list(zip(rows, rows[1:])) + ([(rows[-1], rows[0])] if close else [])
    for a, b in pairs:
        n = len(a)
        for i in range(n):
            bm.faces.new((a[i], a[(i + 1) % n], b[(i + 1) % n], b[i]))
    if cap0:
        bm.faces.new(rows[0])
    if cap1:
        bm.faces.new(rows[-1])
    return K.solid(name, bm, m, 40)


def put(objs, M):
    return K.place(objs, M)


def at(x, y, z):
    return Matrix.Translation((x, y, z))


def rot(a, ax):
    return Matrix.Rotation(rad(a), 4, ax)


def emit(name, colour, power, base=None, rough=.35):
    m = K.plastic(name, base or colour, rough, smudge=0)
    p = m.node_tree.nodes["Principled BSDF"]
    p.inputs["Emission Color"].default_value = (*K.rgb(colour), 1)
    p.inputs["Emission Strength"].default_value = power
    return m


def point(x, y, z, energy, colour, r=.08):
    bpy.ops.object.light_add(type="POINT", location=(x, y, z))
    o = bpy.context.object
    o.data.energy, o.data.color, o.data.shadow_soft_size = energy, K.rgb(colour), r
    return o


def rivet(x, y, z, axis="front", r=.05, m=None):
    K.turn([(r, 0), (r * .96, r * .25), (r * .75, r * .52), (r * .4, r * .68), (0, r * .74)], m or chrome2, (x, y, z), axis, seg=24, name="Rivet")


# ---- the head ----------------------------------------------------------------------------------------------------------------
def head():
    r, t = .52, .075
    loops = []
    for k in range(7):                                              # rolled chin
        a = k / 6 * pi / 2
        q = .22 * (1 - sin(a))
        loops.append(footprint(W - q, D / 2 - q, r - q * .8, .22 * (1 - cos(a))))
    loops.append(footprint(W, D / 2, r, RIM - .02))
    loops.append(footprint(W - .02, D / 2 - .02, r - .02, RIM))
    loops.append(footprint(W - t, D / 2 - t, r - t, RIM))
    loops.append(footprint(W - t, D / 2 - t, r - t, .16))
    o = loft(loops, sea, "Head", True, True)
    # holes: the empty socket, the recess of the mouth, the bodged switch (nobody measured that one)
    K.cut(o, K.turn([(.50, -.4), (.50, .4)], None, (EX, 0, EZ), seg=72))
    K.cut(o, K.box(-MW, -.4, MZ - MH, MW, .3, MZ + MH, None, .08))
    o.data.materials.append(inner)
    for f in o.data.polygons:                                       # the inside is primer
        c, n = f.center, f.normal
        if .09 < c.y < D - .09 and abs(c.x) < W - .06 and c.z > .1 and abs(n.z) < .9:
            f.material_index = 1
    # chrome band round the brow, chrome skid round the chin
    for z, h, g in ((RIM - .075, .05, .022), (.27, .028, .016)):
        lp = [footprint(W + g * s, D / 2 + g * s, r + g * s, z + h * c) for s, c in ((-.2, -1), (.5, -1), (1, -.6), (1, .6), (.5, 1), (-.2, 1))]
        loft(lp, chrome2, "Band")
    for x in (-.42, .55, 1.0, 1.45):
        rivet(x, 0, RIM - .21, r=.042)
    for x in (-1.42, -.71, 0, .71, 1.42):
        rivet(x, 0, .39, r=.042)
    for y in (.65, 1.35, 2.05):
        for z in (RIM - .21, .39):
            rivet(-W, y, z, "left", .042)
            rivet(W, y, z, "right", .042)


EX, EZ, ER = .93, 1.73, .50
MW, MH, MZ = 1.24, .40, .83


def iris(name, colour, power):
    """A lit iris behind the glass: spokes, a dark pupil, a dark edge."""
    if name in K.MATS:
        return K.MATS[name]
    m = K.MATS[name] = bpy.data.materials.new(name)
    m.use_nodes = True
    N = K.Nodes(m)
    s = N.add("SeparateXYZ", {0: N.add("TexCoord").outputs["Object"]}).outputs
    rr = N.math("SQRT", N.math("ADD", N.math("MULTIPLY", s[0], s[0]), N.math("MULTIPLY", s[2], s[2])))
    ang = N.math("ARCTAN2", s[0], s[2])
    n = N.add("TexNoise", {"Vector": N.add("CombineXYZ", {0: N.math("MULTIPLY", N.math("SINE", ang), 5.0), 1: N.math("MULTIPLY", N.math("COSINE", ang), 5.0), 2: N.math("MULTIPLY", rr, 1.2)}).outputs[0], "Scale": 2.4, "Detail": 4.0}).outputs[0]
    fib = N.add("MapRange", {0: n, 1: .34, 2: .66, 3: .35, 4: 1.0}).outputs[0]
    ramp = N.add("ValToRGB", {0: N.math("DIVIDE", rr, .43)})
    e = ramp.color_ramp.elements
    e[0].position, e[0].color = .30, (.012, .012, .012, 1)
    e[1].position, e[1].color = 1.0, (.03, .03, .03, 1)
    for p, v in ((.35, 1.0), (.55, .72), (.80, .42), (.92, .10)):
        ramp.color_ramp.elements.new(p).color = (v, v, v, 1)
    k = N.math("MULTIPLY", fib, N.add("RGBToBW", {0: ramp.outputs[0]}).outputs[0])
    c = N.mix(k, tuple(v * .05 for v in K.rgb(colour)), K.rgb(colour))
    N.put(N.p.inputs["Base Color"], c)
    N.p.inputs["Roughness"].default_value = .4
    N.put(N.p.inputs["Emission Color"], (*K.rgb(colour), 1))
    N.put(N.p.inputs["Emission Strength"], N.math("MULTIPLY", k, power))
    return m


def eye(colour, power, back=False):
    """Built at the origin looking at us: chrome bezel, iris, glass dome; with a can behind when it has fallen out."""
    K.turn([(ER * 1.02, -.05), (ER * 1.20, 0), (ER * 1.20, .05), (ER * 1.15, .10), (ER * 1.05, .125), (ER * .95, .115), (ER * .90, .07), (ER * .88, -.04)], chrome, seg=112, close=False, name="Bezel")
    K.turn([(ER * .93, .035), (0, .035)], iris("Iris %s %s" % (colour, power), colour, power), seg=96, close=False, name="Iris")
    dome = [(ER * .92 * cos(a), .05 + .27 * sin(a)) for a in [k / 16 * pi / 2 for k in range(17)]]
    dome[-1] = (0, dome[-1][1])
    K.turn(dome, K.glass("eye", (255, 246, 232), thin=True), seg=96, close=False, sharp=80, name="Eye glass")
    if back:
        K.turn([(ER * 1.02, -.02), (ER * .98, -.12), (ER * .95, -.42), (ER * .85, -.52), (ER * .3, -.56), (ER * .28, -.66), (0, -.66)], tin, seg=80, close=False, name="Eye can")


def eyes():
    with K.made() as n:
        eye(AMBER, pick(.42, 4.8))
    put(n.objs, at(-EX, 0, EZ))
    point(-EX, -.80, EZ, pick(.35, 8.0), AMBER, .3)
    # the empty socket
    K.turn([(ER * 1.02, -.05), (ER * 1.20, 0), (ER * 1.20, .05), (ER * 1.15, .10), (ER * 1.05, .125), (ER * .97, .115), (ER * .95, .06), (ER * .95, -.10)], chrome, (EX, 0, EZ), seg=112, close=False, name="Socket")
    # the one that fell out: it hangs beside the cheek and looks somewhere else
    M = at(*DANGLE) @ rot(24, "Z") @ rot(15, "X") @ rot(-14, "Y")
    with K.made() as n:
        eye(RED if BENT else AMBER, pick(.42, 5.6), True)
        if 1:
            o = point(-.1, -.85, .15, pick(.25, 11.0), pick(AMBER, RED), .3)
    put(n.objs, M)
    tail = M @ Vector((0, .64, .02))
    for k, c in enumerate(((160, 50, 40), (24, 26, 26), (196, 150, 54))):
        w = K.plastic("wire %d" % k, c, .38)
        q = (k - 1) * .075
        pts = [(EX - .12 + q, .7, EZ + .10), (EX + .02 + q, .12, EZ - .12 + .02 * k), (EX + .12 + q * 1.4, -.20 - .03 * k, EZ - .22 + .05 * k), (EX + .36 + q * 1.5, -.36 - .02 * k, EZ - .50 + .05 * k),
               (tail.x - .06 + q * .5, tail.y - .02 + .05 * k, tail.z + .34), (tail.x + q * .25, tail.y, tail.z + .01), (tail.x + q * .2, tail.y - .1, tail.z - .02)]
        K.tube(pts, .034, w, name="Eye wire")


DANGLE = (1.86, -.62, .50)


def mouth():
    K.box(-MW - .02, .13, MZ - MH - .02, MW + .02, .2, MZ + MH + .02, dark, 0)
    o = K.prism([K.rounded(-MW - .10, MZ - MH - .10, MW + .10, MZ + MH + .10, .17), K.rounded(-MW, MZ - MH, MW, MZ + MH, .08)], -.06, .02, chrome, .028, seg=5, name="Mouth frame")
    K.prism([K.rounded(-MW - .01, MZ - MH - .01, MW + .01, MZ + MH + .01, .08), K.rounded(-MW + .03, MZ - MH + .03, MW - .03, MZ + MH - .03, .06)], -.01, .13, dark, .004, name="Mouth wall")
    cols, rows = 16, 11
    pw, ph = (2 * MW - .16) / cols, (2 * MH - .12) / rows
    calm = [0, 0, 1, 1, 0, 0, 0, 1, 1, 0, 0, 0, 0, 1, 0, 0]
    wild = [1, 4, 2, 5, 3, 5, 1, 4, 5, 2, 5, 4, 1, 3, 5, 2]
    off = K.plastic("led off", (44, 33, 24), .3)
    for i in range(cols):
        for j in range(rows):
            away = abs(j - 5)
            on = away <= (wild if BENT else calm)[i]
            t = away / 5
            c = tuple(AMBER[q] * (1 - t) + RED[q] * t for q in range(3))
            m = emit("led %d" % away, c, pick(.55, 1.7), tuple(v * .5 for v in c)) if on else off
            x, z = -MW + .08 + pw * (i + .5), MZ - MH + .06 + ph * (j + .5)
            K.box(x - pw * .41, .07, z - ph * .34, x + pw * .41, .14, z + ph * .34, m, .010, 2, name="Cell")


def ears():
    for s, ax in ((-1, "left"), (1, "right")):
        p = (s * W, 1.42, 1.58)
        K.turn([(.60, -.02), (.60, .05), (.56, .08), (.50, .085)], chrome2, p, ax, seg=96, name="Ear plate")
        K.turn([(.47, .07), (.47, .30), (.43, .34), (.36, .345)], brick, p, ax, seg=240, flutes=40, depth=.06, name="Ear dial", close=False)
        K.turn([(.37, .33), (.35, .37), (.14, .375), (.12, .43), (0, .44)], brass, p, ax, seg=80, name="Ear cap", close=False)


def neck():
    K.turn([(.98, -.10), (.98, -.03), (.92, .02), (.6, .02)], chrome2, (0, D / 2, 0), "up", seg=96, name="Collar")
    turns, pts = 3.0, []
    for k in range(int(turns * 20) + 1):
        a = k / 20 * TAU + pi / 2
        pts.append((.76 * cos(a), D / 2 + .76 * sin(a), FLOOR + .13 + (-.14 - FLOOR - .10) * k / (turns * 20)))
    K.tube(pts, .068, chrome, name="Spring", res=6)
    K.turn([(1.10, 0), (1.12, .02), (1.12, .11), (1.05, .16), (.5, .17)], sea, (0, D / 2, FLOOR), "up", seg=112, name="Foot")


FLOOR = -.66


# ---- the skull cap --------------------------------------------------------------------------------------------------------------
def lid():
    r, t, R_ = .52, .07, .42
    with K.made() as n:
        out = [footprint(W - .02, D / 2 - .02, r - .02, 0), footprint(W, D / 2, r, .02), footprint(W, D / 2, r, CAP - R_)]
        ins = [footprint(W - t, D / 2 - t, r - t, 0), footprint(W - t, D / 2 - t, r - t, CAP - R_)]
        for k in range(1, 10):
            a = k / 9 * pi / 2
            q = R_ * (1 - cos(a))
            out.append(footprint(W - q, D / 2 - q, r - q * .35, CAP - R_ + R_ * sin(a)))
            q2 = (R_ - t) * (1 - cos(a))
            ins.append(footprint(W - t - q2, D / 2 - t - q2, r - t - q2 * .35, CAP - R_ + (R_ - t) * sin(a)))
        loft(list(reversed(out)), sea, "Skull cap", True)
        loft(ins, inner, "Skull cap inside", False, True)
        lp = [footprint(W - .02 - t * s, D / 2 - .02 - t * s, r - .02 - t * s, -.001) for s in (0, .75)]
        loft(lp, tin, "Skull cap edge")
        lp = [footprint(W + .02 * s, D / 2 + .02 * s, r + .02 * s, .075 + .045 * c) for s, c in ((-.2, -1), (.5, -1), (1, -.6), (1, .6), (.5, 1), (-.2, 1))]
        loft(lp, chrome2, "Cap band")
        for x in (-1.35, -.68, 0, .68, 1.35):
            rivet(x, 0, .21, r=.042)
        # pressed ribs and a paper patch on the inside
        for x in (-1.05, 1.05):
            K.tube([(x, .55, CAP - t), (x, D - .55, CAP - t)], .05, inner, smooth=False, name="Rib")
        for x in (-1.1, 1.1):                                        # the hinges
            K.turn([(.07, -.26), (.07, .26)], steel, (x, D + .05, -.01), "right", seg=32, name="Hinge")
    M = at(0, D, RIM + .03) @ rot(3.0, "Y") @ rot(-LID, "X") @ at(0, -D, 0)
    put(n.objs, M)
    # the aerial, knocked crooked
    b = M @ Vector((1.38, .52, CAP - .02))
    u = (M.to_3x3() @ Vector((0, 0, 1))).normalized()
    side = u.orthogonal().normalized()
    s2 = u.cross(side)
    with K.made() as n:
        K.turn([(.20, -.02), (.20, .04), (.13, .10), (.09, .20), (0, .20)], chrome2, (0, 0, 0), "up", seg=64, name="Aerial foot")
        hel = [(.075 * cos(k / 14 * TAU), .075 * sin(k / 14 * TAU), .16 + .30 * k / 70) for k in range(71)]
        K.tube(hel, .020, steel, res=4, name="Aerial spring")
    put(n.objs, at(*b) @ u.to_track_quat("Z", "Y").to_matrix().to_4x4())
    p0 = b + u * .44
    tip = Vector((2.62, p0.y - .1, p0.z - .30))
    K.tube([p0 - u * .1, p0 + u * .12 + Vector((0, 0, .06)), p0.lerp(tip, .55) + Vector((.05, .05, .32)), tip], .030, chrome, name="Aerial")
    with K.made() as n:
        K.turn([(.05, -.06), (.085, 0), (.085, .06), (.06, .08)], brass, (0, 0, 0), "up", seg=40, name="Bulb cap")
        K.ball(0, 0, .20, .15, K.glass("bulb", (255, 236, 214), thin=True), name="Bulb")
        K.ball(0, 0, .19, .045, emit("bulb core", AMBER, pick(.9, 7)), name="Bulb core")
    put(n.objs, at(*tip) @ rot(140, "Y"))


# ---- what is inside ---------------------------------------------------------------------------------------------------------------
def dip(u, v, n, s=1.0, upright=False):
    """A chip on the board (board space: x along, z up, the board's face at y = 0 looking at us)."""
    p = .105 * s
    L, H = n / 2 * p + .05, .15 * s
    with K.made() as q:
        K.box(-L, -.16, -H, L, -.045, H, black, .014, 2, name="Chip")
        K.turn([(.035, 0), (0, .001)], dark, (-L + .035, -.16, 0), seg=20, name="Notch")
        for k in range(n):
            x = (k - (n - 1) / 2) * p
            for sg in (-1, 1):
                K.box(x - .018, -.11, sg * H - .008, x + .018, -.095, sg * (H + .045) + .008, solder, .003, 1, name="Leg")
                K.box(x - .018, -.11, sg * (H + .04) - .007, x + .018, .0, sg * (H + .04) + .007, solder, .003, 1, name="Leg")
    put(q.objs, at(u, 0, v) @ rot(90 if upright else 0, "Y"))


def resistor(u, v, bands, up=False):
    body = K.plastic("resistor", (196, 168, 122), .4)
    with K.made() as q:
        K.turn([(0, -.13), (.035, -.13), (.047, -.10), (.040, -.06), (.040, .06), (.047, .10), (.035, .13), (0, .13)], body, (0, -.055, 0), "right", seg=28, name="Resistor")
        for k, c in enumerate(bands):
            x = -.095 + k * .05
            K.turn([(.0490 if abs(x) > .07 else .0415, x - .010), (.0490 if abs(x) > .07 else .0415, x + .010)], K.plastic("band %s" % (c,), c, .4), (0, -.055, 0), "right", seg=28, close=False, name="Code")
        K.tube([(-.20, .0, 0), (-.20, -.05, 0), (.20, -.05, 0), (.20, 0, 0)], .010, solder, smooth=False)
    put(q.objs, at(u, 0, v) @ rot(90 if up else 0, "Y"))


BW, BH = 1.52, 1.56                                                  # half width and height of the board


def pcb():
    with K.made() as n:
        K.prism([K.rounded(-BW, 0, BW, BH, .06)] + [K.circle(sx * (BW - .13), z, .045, 24) for sx in (-1, 1) for z in (.13, BH - .13)], 0, .055, board, .006, name="Board")
        for sx in (-1, 1):
            for z in (.13, BH - .13):
                K.turn([(.085, 0), (.085, .004), (.05, .005)], brass, (sx * (BW - .13), 0, z), seg=32, close=False, name="Eyelet")
        # tracks: 45 degree runs in families of parallel lines, each ending in a pad
        for x0, z0, dx, bend, dz, cnt, gap in ((-1.30, 1.27, .55, -.16, .0, 4, .045), (-.12, 1.30, .50, -.20, .30, 5, .042), (.62, .95, .22, .18, .40, 4, .045), (-1.34, .62, .30, .20, .45, 5, .042),
                                               (-.40, .30, .50, .15, .55, 5, .042), (.75, .42, .28, -.17, .30, 4, .045)):
            for k in range(cnt):
                z = z0 - k * gap
                pts = [(x0, -.002, z), (x0 + dx - k * gap * .4 * (1 if bend < 0 else -1), -.002, z)]
                x = pts[-1][0]
                pts.append((x + abs(bend), -.002, z + bend))
                pts.append((x + abs(bend) + dz + .05 * k, -.002, z + bend))
                K.tube(pts, .010, trace, smooth=False, name="Track")
                for q in (pts[0], pts[-1]):
                    K.turn([(.021, 0), (.018, .010), (0, .014)], solder, (q[0], 0, q[2]), seg=16, name="Pad")
        dip(-.82, .98, 7, 1.12)
        dip(.06, .98, 4, 1.12)
        dip(-.30, .50, 10, 1.1)
        # the crystal can
        lp = [[Vector((x, y, z)) for x, y in K.rounded(.38 + q, -.21 + q, .76 - q, -.03 - q, .075, 6)] for q, z in ((-.02, .90), (-.02, .93), (0, .935), (0, 1.20), (.015, 1.225), (.045, 1.232))]
        loft(lp, steel, "Crystal", True, True)
        resistor(-1.28, .98, ((150, 60, 40), (40, 40, 40), (190, 120, 50)), True)
        resistor(-1.12, .98, ((190, 150, 60), (110, 70, 140), (150, 60, 40)), True)
        resistor(.94, .70, ((60, 110, 80), (60, 80, 130), (190, 150, 60)))
        for x, z, c in ((.02, .80, (186, 120, 52)), (.98, .52, (186, 120, 52))):
            K.turn([(0, -.03), (.06, -.026), (.085, 0), (.06, .026), (0, .03)], K.plastic("disc cap", c, .4), (x, -.10, z), seg=36, sharp=80, name="Disc cap")
    put(n.objs, BOARD)
    return BOARD


BOARD = at(.02, 1.62, RIM - .10) @ rot(-13, "X")


def lytic(x, y, z, r, h, colour, stripe=(206, 204, 190), lean=0):
    m = K.plastic("sleeve %s" % (colour,), colour, .30, .3)
    with K.made() as n:
        K.turn([(r * .94, 0), (r, .015), (r, .05), (r * .93, .07), (r, .09), (r, h - .03), (r * .97, h - .005), (r * .86, h)], m, (0, 0, 0), "up", seg=56, close=False, name="Sleeve")
        K.turn([(r * .88, h - .006), (0, h - .004)], tin, (0, 0, 0), "up", seg=48, name="Can top")
        for a in (0, 90):
            with K.made() as q:
                K.box(-r * .6, -.006, h - .008, r * .6, .006, h - .002, dark, 0)
            put(q.objs, rot(a + 30, "Z"))
        bm = bmesh.new()
        a0, rows = rad(-105), []
        for k in range(9):
            a = a0 + k / 8 * rad(38)
            rows.append([bm.verts.new((1.004 * r * cos(a), 1.004 * r * sin(a), v)) for v in (.10, h - .03)])
        for a, b in zip(rows, rows[1:]):
            bm.faces.new((a[0], b[0], b[1], a[1]))
        K.solid("Stripe", bm, K.plastic("stripe", stripe, .35), 80)
    put(n.objs, at(x, y, z) @ rot(lean, "Y"))


DECK = RIM - .12


def haze():
    """The glow that fills a hot valve: adds light, hides nothing. Same skin in both states, only its strength differs."""
    if "Haze" in K.MATS:
        return K.MATS["Haze"]
    m = K.MATS["Haze"] = bpy.data.materials.new("Haze")
    m.use_nodes = True
    N = K.Nodes(m)
    f = N.math("POWER", N.math("SUBTRACT", 1.0, N.add("LayerWeight", {"Blend": .5}).outputs["Facing"]), 2.2)
    e = N.add("Emission", {"Color": K.rgb((255, 112, 26)), "Strength": N.math("MULTIPLY", f, pick(.015, .62))})
    a = N.add("AddShader", {0: N.add("BsdfTransparent").outputs[0], 1: e.outputs[0]})
    N.put(N.t.nodes["Material Output"].inputs[0], a.outputs[0])
    return m


def guts():
    o = K.box(-W + .22, .22, DECK - .06, W - .22, D - .25, DECK, tin, .02, name="Deck")
    pcb()
    for k, (c, h) in enumerate((((36, 92, 98), .66), ((158, 60, 46), .54), ((36, 92, 98), .72), ((206, 158, 52), .50))):
        lytic(-.44 + k * .33, .92 + .03 * (k % 2), DECK, .145, h, c, lean=(-3, 2, -1, 4)[k])
    # the valves, stage right
    hot = pick(1.0, 12)
    for x, y, h, r in ((1.12, .84, 1.42, .235), (1.64, 1.02, 1.42, .235)):
        with K.made() as n:
            K.valve(x, y, DECK + .02, h, r, hot)
            K.turn([(r * .30, .36), (r * .74, .42), (r * .78, .70), (r * .74, .98), (r * .30, 1.05)], haze(), (x, y, DECK + .02), "up", seg=64, close=False, sharp=80, name="Haze")
        for q in n.objs:
            if q.type == "LIGHT":
                q.data.energy *= pick(.9, 3.0)
                q.location.y -= .05
    # the loudspeaker, wedged in with glue
    with K.made() as n:
        K.speaker(0, 0, .60, 0, cone=(150, 128, 98), dust=(96, 80, 62), bolts=4, basket=(176, 178, 178))
        K.turn([(.50, -.02), (.34, -.26), (.30, -.27)], tin, seg=48, close=False, name="Basket back")
        K.turn([(.30, -.24), (.30, -.44), (.27, -.46), (0, -.46)], steel, seg=64, close=False, name="Magnet")
    put(n.objs, SPK)
    blob([(-1.58, .34, DECK + .10, .20), (-1.38, .30, DECK + .06, .22), (-1.18, .30, DECK + .10, .17), (-1.05, .32, DECK + .02, .15), (-1.45, .22, DECK + .22, .14)])
    q = BOARD @ Vector((.57, -.12, .88))
    blob([(q.x - .17, q.y - .05, q.z - .02, .11), (q.x + .02, q.y - .08, q.z - .03, .13), (q.x + .19, q.y - .04, q.z, .10), (q.x + .06, q.y - .06, q.z - .14, .08), (q.x + .07, q.y - .06, q.z - .22, .06)])


SPK = at(-1.30, .62, RIM + .50) @ rot(-10, "Z") @ rot(-10, "X") @ rot(-6, "Y")


def blob(balls):
    mb = bpy.data.metaballs.new("Glue")
    mb.resolution = mb.render_resolution = .025
    mb.threshold = .35
    o = K.link(bpy.data.objects.new("Glue" + str(len(bpy.data.objects)), mb))
    for x, y, z, r in balls:
        e = mb.elements.new()
        e.co, e.radius = (x, y, z), r * 1.45
    bpy.context.view_layer.update()
    me = bpy.data.meshes.new_from_object(o.evaluated_get(bpy.context.evaluated_depsgraph_get()))
    bpy.data.objects.remove(o)
    for p in me.polygons:
        p.use_smooth = True
    me.materials.clear()
    me.materials.append(glue)
    return K.link(bpy.data.objects.new("Hot glue", me))


# ---- the bends --------------------------------------------------------------------------------------------------------------------
def clip(tip, d, colour, s=1.5, open_=7, view=(0, 1, 0)):
    """A crocodile clip whose jaws close on `tip`, pointing along d. Returns the point and direction where its lead starts."""
    d = Vector(d).normalized()
    y = Vector(view)
    y = (y - d * y.dot(d)).normalized()
    z = d.cross(y)
    M = Matrix((d, y, z)).transposed().to_4x4()
    boot = K.plastic("boot %s" % (colour,), colour, .42, .15)
    with K.made() as n:
        for sg in (1, -1):
            up = [(-.36, .015), (-.36, .045), (-.20, .062), (-.02, .030), (0, .012), (0, .0)]
            for k in range(7):                                       # teeth
                x = -.012 - k * .022
                up += [(x, .010), (x - .011, .0)]
            up += [(-.20, .012)]
            with K.made() as q:
                K.prism([[(x, sg * v) for x, v in (up if sg > 0 else list(reversed(up)))]], -.034, .034, steel, .003, seg=1, name="Jaw")
            put(q.objs, at(-.30, 0, 0) @ rot(-sg * open_, "Y") @ at(.30, 0, 0))
        K.turn([(.040, -.80), (.046, -.78), (.050, -.66), (.062, -.60), (.080, -.50), (.092, -.36), (.094, -.27), (.086, -.255), (.076, -.26), (.07, -.32)], boot, (0, 0, 0), "right", seg=40, close=False, name="Boot")
        for x in (-.75, -.71, -.67):
            K.turn([(.044, x - .010), (.056, x), (.044, x + .010)], boot, (0, 0, 0), "right", seg=32, close=False, name="Boot rib")
    put(n.objs, at(*tip) @ M @ Matrix.Scale(s, 4))
    return Vector(tip) - d * .79 * s, -d


def lead(a, b, mids, colour, r=.042):
    """a, b: (point, direction away from the clip)."""
    m = K.plastic("lead %s" % (colour,), colour, .36, .2)
    pts = [a[0] - a[1] * .04, a[0] + a[1] * .22] + [Vector(p) for p in mids] + [b[0] + b[1] * .22, b[0] - b[1] * .04]
    return K.tube(pts, r, m, name="Lead", res=20)


LRED, LYEL, LGRN, LBLU = (176, 54, 42), (206, 158, 52), (74, 128, 84), (62, 112, 142)


def bends():
    # 1 red: a chip leg on the board -> the left ear. Its jaws spark.
    leg = BOARD @ Vector((-.47, -.12, 1.20))
    a = clip(leg, (.40, .52, -.72), LRED)
    b = clip((-W - .42, 1.20, 1.62), (.55, .1, -.75), LRED)
    lead(a, b, [(-1.55, -.12, RIM + 1.98), (-2.45, .12, RIM + 1.58), (-3.08, .60, RIM + .72)], LRED)
    # 2 yellow: over the brow to the frame of the mouth, held down by tape
    c = clip(BOARD @ Vector((.42, -.12, .84)), (-.25, .35, .75), LYEL)
    e = clip((-EX - .30, -.10, EZ - .56), (.72, .10, .42), LYEL, view=(0, 1, 0), s=1.25)
    # 3 green: right ear -> the chip, high over the valves
    f = clip(BOARD @ Vector((.24, -.12, 1.22)), (-.42, .55, -.70), LGRN)
    g = clip((W + .42, 1.22, 1.66), (-.5, .1, -.8), LGRN)
    lead(f, g, [(1.45, -.12, RIM + 1.98), (2.32, .14, RIM + 1.55), (2.98, .62, RIM + .74)], LGRN)
    return c, e


def yellow(c, e):
    lead(c, e, [(.30, .30, RIM + .14), (-.15, -.10, RIM - .06), (-.62, -.06, RIM - .33), (-1.50, -.05, RIM - .30), (-2.16, -.25, EZ + .30), (-2.42, -.35, EZ - .55)], LYEL)


def switch():
    """Through a hole nobody measured: chipped paint, a big washer, a bat handle."""
    x, z = .06, 2.20
    bm = bmesh.new()
    q = random.Random(3)
    ring = [bm.verts.new((x + (.175 + q.uniform(-.018, .05)) * cos(k * TAU / 34), -.0035, z + (.175 + q.uniform(-.018, .05)) * sin(k * TAU / 34))) for k in range(34)]
    bm.faces.new(ring)
    K.solid("Chipped", bm, tin, None)
    with K.made() as n:
        K.toggle(0, 0, 0, True, chrome, K.enamel("bat", (168, 62, 47), .25, .5))
        K.ball(0, -.292, .101, .043, K.enamel("bat", (168, 62, 47)), name="Bat end")
    put(n.objs, at(x, -.004, z) @ rot(11, "Y") @ Matrix.Scale(1.7, 4))


def tape(x, z, w, h, turn_):
    """Masking tape: crepe paper, torn ends, it swells where the lead runs beneath."""
    m = K.mat("Masking tape", (206, 182, 128), .72, noise=.12, bump=.005, noise_scale=26, sss=.1)
    bm = bmesh.new()
    q = random.Random(8)
    nx, nz = 60, 16
    e0 = [q.uniform(-.03, .03) for _ in range(nz + 1)]
    e1 = [q.uniform(-.03, .03) for _ in range(nz + 1)]
    rows = []
    for j in range(nz + 1):
        row = []
        for i in range(nx + 1):
            a, b = i / nx, j / nz
            u = -w / 2 + e0[j] + (w + e1[j] - e0[j]) * a
            v = -h / 2 + h * b
            hump = .092 * math.exp(-(v / .062) ** 2) if 1 else 0
            curl = .10 * max(0, (a - .86) / .14) ** 2
            crepe = .0025 * sin(i * 1.9 + .6 * sin(j)) + .002 * sin(i * 4.1 + j)
            row.append(bm.verts.new((u, -.008 - hump - curl - crepe, v)))
        rows.append(row)
    for j in range(nz):
        for i in range(nx):
            bm.faces.new((rows[j][i], rows[j][i + 1], rows[j + 1][i + 1], rows[j + 1][i]))
    o = K.solid("Tape", bm, m, 80)
    s = o.modifiers.new("Thick", "SOLIDIFY")
    s.thickness = .008
    put([o], at(x, 0, z) @ rot(turn_, "Y"))


def spark():
    p = BOARD @ Vector((-.47, -.12, 1.20)) + Vector((-.02, -.10, .02))
    hotm = K.glow("spark", (196, 226, 255), 26)
    q = random.Random(21)
    objs = [K.ball(*p, .035, hotm, name="Spark")]
    for k in range(8):
        a = k * TAU / 8 + q.uniform(-.3, .3)
        L = q.uniform(.16, .40)
        pts = [p]
        for j in range(1, 5):
            t = j / 4
            pts.append(p + Vector((cos(a) * L * t + q.uniform(-.035, .035), -.04 * t, sin(a) * L * t + q.uniform(-.035, .035))))
        objs.append(K.tube(pts, .009, hotm, smooth=False, radii=[1.3, 1.0, .8, .6, .25], name="Spark"))
    o = point(p.x, p.y - .12, p.z, 9.0, (150, 200, 255), .03)
    objs.append(o)
    for o in objs:
        o.hide_render = not BENT


# ---- build -------------------------------------------------------------------------------------------------------------------------
with K.made() as model:
    head()
    eyes()
    mouth()
    ears()
    neck()
    lid()
    guts()
    c, e = bends()
    yellow(c, e)
    switch()
    tape(-1.06, RIM - .31, .72, .36, 3)
    spark()
    if BENT:
        for x, y, z, w in ((-1.0, 2.1, DECK + .3, 26), (.7, 2.15, DECK + .3, 30), (-.05, 2.05, 1.12, 7), (-1.7, .8, DECK - .3, 8), (1.75, 1.6, DECK + .1, 8)):
            point(x, y, z, w, (255, 46, 22), .15)

root = K.link(bpy.data.objects.new("Model", None))
for o in model.objs:
    if o.parent is None:
        o.parent = root
piv = at(0, D / 2, 0)
root.matrix_world = piv @ rot(-YAW, "Z") @ piv.inverted()

# the bench: a dark sheet that curves up behind, no horizon
bench = K.mat("Bench", (15, 27, 28), .52, noise=.25, smudge=.16, spec=.35)
prof = [(-30, FLOOR), (6, FLOOR)] + [(6 + 8 * sin(k / 24 * pi / 2), FLOOR + 8 * (1 - cos(k / 24 * pi / 2))) for k in range(1, 25)] + [(14, 40)]
bm = bmesh.new()
rows = [[bm.verts.new((x, y, z)) for x in (-40, 40)] for y, z in prof]
for a, b in zip(rows, rows[1:]):
    bm.faces.new((a[0], a[1], b[1], b[0]))
sheet = K.solid("Bench", bm, bench, 60)

mid = 2.0
K.lamp("Key", (-6.5, -8.5, 8.5), (0, .8, 2.2), 620, (1.0, .955, .89), 4.0, 4.0)
K.lamp("Fill", (8, -10, 3), (0, 1, 1.8), 120, (.80, .93, 1.0), 6, 6)
K.lamp("Edge right", (6.5, 5.2, 5.0), (0, 1.5, 2.9), 520, (.72, .93, 1.0), 1.4, 6, 70)
K.lamp("Edge left", (-6.5, 5.5, 4.2), (0, 1.5, 3.0), 300, (1.0, .84, .62), 1.2, 5, 60)
K.lamp("Front card", (-1.5, -18, 5.5), (0, 0, 2), 330, (1, .98, .95), 14, 6)
pool = K.lamp("Bench pool", (-1.5, -6.5, 9), (0, .3, FLOOR), 260, (.72, .95, .92), 2.0, 2.0, 40)
only = bpy.data.collections.new("Bench only")                       # it lights the bench, not the robot
only.objects.link(sheet)
pool.light_linking.receiver_collection = only
K.lamp("Pool", (0, 8.6, 10.5), (0, 13.2, 3.6), 260, (.50, .86, .86), 3, 3, 120)
K.world(.30)

scene = bpy.context.scene
K.gpu(scene, 56 if DRAFT else 420)
scene.cycles.adaptive_threshold = .03 if DRAFT else .008
scene.cycles.seed = 7
cam = K.link(bpy.data.objects.new("Camera", bpy.data.cameras.new("Camera")))
p, dist, aim = rad(PITCH), 21.0, Vector((.0, 1.2, 1.90))
cam.location = aim + Vector((0, -dist * cos(p), dist * sin(p)))
cam.rotation_euler = (pi / 2 - p, 0, 0)
cam.data.sensor_width, cam.data.lens, cam.data.clip_end = 36, 88, 200
scene.camera = cam
k = 2 if DRAFT else 3
scene.render.resolution_x, scene.render.resolution_y, scene.render.resolution_percentage = 556 * k, 504 * k, 100
scene.view_settings.view_transform = "Standard"
s = scene.render.image_settings
s.file_format, s.color_mode, s.color_depth = "OPEN_EXR", "RGB", "16"
scene.render.filepath = str(HERE / "work" / (("bent" if BENT else "stock") + ("_draft" if DRAFT else "") + ".exr"))
bpy.ops.render.render(write_still=True)
