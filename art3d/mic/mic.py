"""Voxbotz Send picture: gooseneck microphone on a sea-foam junction box (Blender 5.x).

    blender -b -P mic.py -- [--draft] [--jobs voice_off,voice_glow,synth_off,synth_glow]
    python finish.py

Every job is the same camera and the same geometry (only the patch cable moves). *_off is lit by the studio alone, *_glow by
the lamp (and the grille) alone; light adds up, so finish.py makes *_on = off + glow and the pictures stay pixel-aligned.
One unit is about 5 cm, z is up, the viewer is at -y.
"""
import json
import math
import sys
from pathlib import Path

import bmesh
import bpy
import numpy as np
from bpy_extras.object_utils import world_to_camera_view
from mathutils import Matrix, Vector

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[2] / "GreasyCratez-Handbook" / "shared" / "gear3d"))
import kit as K  # noqa: E402  (materials, lathe, box, lights; read only)

A = K.ARGS
DRAFT = "--draft" in A
JOBS = (A[A.index("--jobs") + 1] if "--jobs" in A else "voice_off,voice_glow,synth_off,synth_glow").split(",")
W, H = 556, 504
TAU = math.tau
WORK = HERE / "work"
WORK.mkdir(exist_ok=True)
K.reset()
scene = bpy.context.scene

# ---- materials -------------------------------------------------------------------------------------------------------------------
CHROME = K.mat("Mic chrome", (222, 224, 226), .07, 1.0, smudge=.06)
SATIN = K.mat("Satin chrome", (206, 208, 210), .22, 1.0, smudge=.10)
WIRE = K.mat("Mesh wire", (216, 214, 208), .20, 1.0)
BRASS = K.mat("Brass", (196, 158, 88), .20, 1.0, smudge=.12)
FOAM = K.enamel("sea-foam", (166, 204, 190), .26, .8, noise=.05, dust=.03)
CREAM = K.plastic("cream", (226, 215, 190), .30, .35, sss=.1)
DARK = K.plastic("hole", (4, 5, 5), .9)
RUBBER = K.mat("Rubber", (14, 16, 16), .7)
AMBER = K.enamel("amber ring", (226, 146, 52), .26, .8, noise=.02, dust=0)
BLUE = K.enamel("blue ring", (70, 160, 172), .26, .8, noise=.02, dust=0)
YARN = K.mat("Yarn brick", (158, 66, 51), .85, spec=.2, sheen=.3)
YARN2 = K.mat("Yarn cream", (222, 208, 178), .85, spec=.2, sheen=.3)
CORE = K.mat("Cable core", (60, 24, 20), .9)
FLOOR = K.mat("Floor", (9, 26, 27), .42, spec=.25)


def emitter(name, base, rough=.5):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    p = m.node_tree.nodes["Principled BSDF"]
    p.inputs["Base Color"].default_value = (*K.rgb(base), 1)
    p.inputs["Roughness"].default_value = rough
    p.inputs["Emission Strength"].default_value = 0
    return m


def light_up(m, colour, power):
    p = m.node_tree.nodes["Principled BSDF"]
    p.inputs["Emission Color"].default_value = (*colour, 1)
    p.inputs["Emission Strength"].default_value = power


INSIDE = emitter("Mic inside", (12, 11, 10), .9)
_n = K.Nodes(INSIDE)                                           # hottest where one looks straight in
_f = _n.add("LayerWeight", {"Blend": .5}).outputs["Facing"]
INSIDE_LEVEL = _n.math("MULTIPLY", _n.math("POWER", _n.math("SUBTRACT", 1.0, _f), 1.6), 1.0)
_n.put(_n.p.inputs["Emission Strength"], INSIDE_LEVEL)
BULB = emitter("Lamp frosted", (92, 94, 90), .35)


# ---- helpers ---------------------------------------------------------------------------------------------------------------------
def spline(pts, step=.02):
    """Even samples along a centripetal Catmull-Rom curve."""
    p = [Vector(q) for q in pts]
    p = [p[0] * 2 - p[1]] + p + [p[-1] * 2 - p[-2]]
    out = []
    for a, b, c, d in zip(p, p[1:], p[2:], p[3:]):
        t0 = 0
        t1 = t0 + (b - a).length ** .5
        t2 = t1 + (c - b).length ** .5
        t3 = t2 + (d - c).length ** .5
        for k in range(200):
            t = t1 + (t2 - t1) * k / 200
            a1 = a * ((t1 - t) / (t1 - t0)) + b * ((t - t0) / (t1 - t0))
            a2 = b * ((t2 - t) / (t2 - t1)) + c * ((t - t1) / (t2 - t1))
            a3 = c * ((t3 - t) / (t3 - t2)) + d * ((t - t2) / (t3 - t2))
            b1 = a1 * ((t2 - t) / (t2 - t0)) + a2 * ((t - t0) / (t2 - t0))
            b2 = a2 * ((t3 - t) / (t3 - t1)) + a3 * ((t - t1) / (t3 - t1))
            out.append(b1 * ((t2 - t) / (t2 - t1)) + b2 * ((t - t1) / (t2 - t1)))
    out.append(p[-2])
    P = np.array(out)
    s = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(P, axis=0), axis=1))])
    n = max(8, int(s[-1] / step))
    q = np.linspace(0, s[-1], n)
    return np.stack([np.interp(q, s, P[:, k]) for k in range(3)], 1), q


def frames(P):
    T = np.gradient(P, axis=0)
    T /= np.linalg.norm(T, axis=1)[:, None]
    n = np.cross(T[0], (0, 0, 1.0))
    if np.linalg.norm(n) < .1:
        n = np.cross(T[0], (0, 1.0, 0))
    N = []
    for t in T:
        n = n - t * np.dot(n, t)
        n /= np.linalg.norm(n)
        N.append(n)
    N = np.array(N)
    return T, N, np.cross(T, N)


def sweep(P, radii, m, seg=48, name="Sweep"):
    _, N, B = frames(P)
    a = np.arange(seg) * TAU / seg
    V = P[:, None] + radii[:, None, None] * (np.cos(a)[None, :, None] * N[:, None] + np.sin(a)[None, :, None] * B[:, None])
    F = []
    for i in range(len(P) - 1):
        for j in range(seg):
            k = (j + 1) % seg
            F.append((i * seg + j, i * seg + k, (i + 1) * seg + k, (i + 1) * seg + j))
    F += [tuple(range(seg)), tuple(range((len(P) - 1) * seg, len(P) * seg))]
    me = bpy.data.meshes.new(name)
    me.from_pydata(V.reshape(-1, 3).tolist(), [], F)
    bm = bmesh.new()
    bm.from_mesh(me)
    return K.solid(name, bm, m, 85)


def braid(P, s, R, n=10, yarn=.0165, lift=.008):
    """A woven cloth jacket: n yarns each way round, over one, under one."""
    sweep(P, np.full(len(P), R - .004), CORE, 24, "Core")
    _, N, B = frames(P)
    k = 1.15 / R
    for way in (1, -1):
        for i in range(n):
            a = TAU * i / n + way * k * s
            r = R + way * lift * np.cos(n * k * s)
            Q = P + r[:, None] * (np.cos(a)[:, None] * N + np.sin(a)[:, None] * B)
            tracer = i % 5 == 0
            sweep(Q, np.full(len(Q), yarn), YARN2 if tracer else YARN, 7, "Yarn")


def aim(at, direction, roll=0.0):
    """Matrix that puts a part turned about +z at `at`, with its +z along `direction`."""
    q = Vector(direction).normalized().to_track_quat("Z", "Y").to_matrix().to_4x4()
    return Matrix.Translation(at) @ q @ Matrix.Rotation(roll, 4, "Z")


def rounded_profile(pts, r=.02, n=4):
    """Round the corners of a (radius, height) outline."""
    P = [Vector(p) for p in pts]
    out = [P[0]]
    for a, b, c in zip(P, P[1:], P[2:]):
        u, v = (a - b), (c - b)
        q = min(r, u.length * .45, v.length * .45)
        p0, p1 = b + u.normalized() * q, b + v.normalized() * q
        out += [p0.lerp(b, t).lerp(b.lerp(p1, t), t) for t in np.linspace(0, 1, n + 1)]
    out.append(P[-1])
    return [(max(0, p.x), p.y) for p in out]


def slab(hx, hy, z, h, corner, edge, m, name):
    """A flat plate with round corners and rolled rims."""
    bm = bmesh.new()
    rows = []
    prof = [(edge * (1 - math.sin(a)), edge * (1 - math.cos(a))) for a in np.linspace(0, math.pi / 2, 6)]
    for inset, up_ in prof + [(i, h - q) for i, q in reversed(prof)]:
        o = K.rounded(-hx + inset, -hy + inset, hx - inset, hy - inset, corner - inset, 12)
        rows.append([bm.verts.new((x, y, z + up_)) for x, y in o])
    for a, b in zip(rows, rows[1:]):
        for i in range(len(a)):
            j = (i + 1) % len(a)
            bm.faces.new((a[i], a[j], b[j], b[i]))
    bm.faces.new(rows[0])
    bm.faces.new(rows[-1])
    return K.solid(name, bm, m, 50, True)


def lathe(pts, m, r=.02, seg=128, close=False, **kw):
    return K.turn(rounded_profile(pts, r), m, axis="up", seg=seg, close=close, sharp=50, **kw)


# ---- the junction box ------------------------------------------------------------------------------------------------------------
YAW = math.radians(-19)
BW, BD, BH, FOOT = 1.38, .80, 1.16, .09           # half width, half depth, height, feet
JX, JZ = .62, FOOT + .55
with K.made() as part:
    K.box(-BW, -BD, FOOT, BW, BD, FOOT + BH, FOAM, .13, 10, name="Body")
    z1 = FOOT + BH
    for z, h in ((FOOT + .035, .085), (z1 - .165, .05)):       # chrome bands round the foot and under the lid
        slab(BW + .020, BD + .020, z, h, .15, .018, CHROME, "Band")
    for x in (-BW + .30, BW - .30):
        for y in (-BD + .25, BD - .25):
            K.turn([(.12, 0), (.13, .02), (.13, FOOT), (.10, FOOT + .02)], RUBBER, (x, y, 0), "up", seg=40, name="Foot")
    for x, ring in ((-JX, AMBER), (JX, BLUE)):                 # the sockets
        y = -BD
        K.turn(rounded_profile([(.375, -.02), (.375, .035), (.335, .05), (.300, .035), (.29, .0)], .014), CHROME, (x, y, JZ), seg=128, close=False, name="Escutcheon")
        K.turn(rounded_profile([(.325, .0), (.325, .062), (.235, .062), (.225, .0)], .02), ring, (x, y, JZ), seg=128, close=False, name="Ring")
        K.turn(rounded_profile([(.245, .02), (.245, .05), (.15, .055)], .006), SATIN, (x, y, JZ), seg=96, close=False, name="Washer")
        K.turn(rounded_profile([(.235, .0), (.235, .10), (.21, .115), (.15, .115)], .012), CHROME, (x, y, JZ), seg=6, close=False, name="Nut")
        K.turn(rounded_profile([(.172, .08), (.172, .165), (.150, .175), (.105, .175), (.098, .15), (.098, -.10)], .012), SATIN, (x, y, JZ), seg=96, close=False, name="Bush")
        K.turn([(.0975, .03), (0, .03)], DARK, (x, y, JZ), seg=48, name="Hole")
    for x in (-BW + .16, BW - .16):                            # four slotted screws on the front
        for z, a in ((FOOT + .235, .5), (z1 - .275, 1.2)):
            K.screw(x, z, -BD + .002, .045, SATIN, True, a * (1 if x < 0 else -1.6))
    # the lamp
    LX, LY = -.62, -.10
    def up(pts, m, x, y, z, r=.012, seg=96, **kw):
        o = K.turn(rounded_profile(pts, r), m, (x, y, z), "up", seg=seg, close=False, **kw)
        return o
    up([(.30, -.01), (.30, .03), (.255, .055), (.245, .14), (.215, .16), (.195, .14), (.195, .02)], CHROME, LX, LY, z1, name="Lamp bezel")
    R = .20
    gem = [(R, .10), (R * 1.0, .17), (R * .86, .265), (R * .56, .335), (R * .22, .362), (0, .366)]
    GLASS = K.glass("jewel", (226, 232, 228), .02, 1.5)
    K.turn(gem, GLASS, (LX, LY, z1), "up", seg=14, sharp=3, close=True, name="Jewel")
    b = K.ball(LX, LY, z1 + .185, .105, BULB, (1, 1, 1.05), 40, name="Bulb")
    K.turn([(.19, .06), (0, .06)], SATIN, (LX, LY, z1), "up", seg=48, name="Reflector")
    # the neck's collar
    NX, NY = .62, .08
    up([(.34, -.01), (.34, .035), (.27, .07), (.195, .105), (.165, .17), (.165, .30), (.145, .325), (.10, .325)], CHROME, NX, NY, z1, .02, name="Collar")
    up([(.171, .20), (.180, .21), (.180, .245), (.171, .255)], BRASS, NX, NY, z1, .004, name="Collar ring")
BOXM = Matrix.Rotation(YAW, 4, "Z")
K.place(part.objs, BOXM)

# ---- the gooseneck ----------------------------------------------------------------------------------------------------------------
p0 = BOXM @ Vector((NX, NY, z1 + .22))
MIC_DIR = Vector((-.72, -.66, -.24)).normalized()
MIC_AT = Vector((.26, .06, 3.98))                 # where the neck enters the tail of the microphone
P, s = spline([p0, p0 + Vector((0, 0, .35)), (p0.x + .24, p0.y + .03, 2.40), (p0.x + .52, .14, 3.02), (p0.x + .52, .18, 3.66),
               (p0.x + .22, .16, 4.08), MIC_AT - MIC_DIR * .24, MIC_AT + MIC_DIR * .04], .0085)
pitch = .076
u = (s / pitch) % 1.0
sweep(P, .094 * (.80 + .20 * np.sqrt(np.clip(1 - (2 * u - 1) ** 2, 0, 1))), SATIN, 40, "Gooseneck")

# ---- the microphone (turned about +z, the grille looks along +z) -------------------------------------------------------------------
R, ZB, CYL = .53, 1.04, .16                                    # radius, where the grille starts, its straight part
ZG = ZB + CYL
with K.made() as part:
    lathe([(.10, -.10), (.150, -.10), (.150, .08), (.185, .11), (.185, .17), (.20, .19)], CHROME, .012, name="Tail nut")
    lathe([(.186, .115), (.193, .12), (.193, .155), (.186, .16)], BRASS, .004, name="Tail ring")
    shell = []
    for t in np.linspace(0, 1, 40):                            # a bullet: an elliptical tail that runs into a straight barrel
        a = t * math.pi / 2
        shell.append((.17 + (R - .17) * math.sin(a), .72 - .55 * math.cos(a)))
    def groove(z, w=.036, deep=.020):
        return [(R, z - w / 2), (R - deep, z - w / 2 + .008), (R - deep, z + w / 2 - .008), (R, z + w / 2)]
    K.turn(shell + [(R, .90)], CHROME, axis="up", seg=192, close=False, sharp=40, name="Shell")
    K.turn(rounded_profile([(R - .01, .755), (R + .012, .76), (R + .012, .925), (R - .01, .93)], .012), FOAM, axis="up", seg=160, close=False, name="Enamel band")
    lathe([(R - .02, .92), (R + .012, .925), (R + .012, .955), (R - .02, .96)], BRASS, .006, name="Brass line")
    lathe([(R - .02, .945), (R + .040, .95), (R + .040, ZB + .02), (R + .008, ZB + .04), (R - .04, ZB + .03)], CHROME, .02, name="Grille ring")
    def dome(a, b, off):                                       # a flat weave wrapped over the pill, so the holes stay even
        rho = np.hypot(a, b) + 1e-9
        r0 = R - .010
        th = np.minimum(rho / r0, math.pi / 2)
        rr = (r0 + off) * np.sin(th)
        zz = ZG + (r0 + off) * np.cos(th) - np.maximum(0, rho - r0 * math.pi / 2)
        return np.stack([rr * a / rho, rr * b / rho, zz], 1)
    d = .062
    reach = R * math.pi / 2 + CYL
    n = int(reach / d) + 1
    for way in (0, 1):
        for i in range(-n, n + 1):
            c = i * d
            lim = math.sqrt(max(0, reach ** 2 - c * c))
            if lim < .1:
                continue
            t = np.arange(-lim, lim, d / 7)
            off = .0085 * np.cos(math.pi * (t / d + i + way))
            Q = dome(np.full_like(t, c), t, off) if way == 0 else dome(t, np.full_like(t, c), off)
            sweep(Q, np.full(len(Q), .0128), WIRE, 7, "Wire")
    q = np.linspace(-reach, reach, 140)                        # one chrome bar over the grille, like an old announcer's microphone
    o = K.tube([tuple(v) for v in dome(np.zeros_like(q), q, .022)], 0, CHROME, smooth=False, flat=(.036, .018), name="Bar")
    K.ball(0, 0, ZG, .445, INSIDE, (1, 1, 1), 64, name="Capsule")
MICM = aim(MIC_AT, MIC_DIR, 0)
K.place(part.objs, MICM)

# ---- the plug and the cloth cable -----------------------------------------------------------------------------------------------------
CR = .066
CABLES = {}
for side, sx in (("voice", -1), ("synth", 1)):
    with K.made() as part:
        with K.made() as plug:                                 # turned about +z = out of the socket
            lathe([(.090, -.10), (.090, .06), (.13, .065), (.165, .08), (.165, .17), (.15, .185)], CHROME, .012, name="Plug collar")
            lathe([(.145, .175), (.158, .19), (.158, .50), (.146, .53)], CREAM, .02, name="Grip")
            lathe([(.150, .30), (.163, .305), (.163, .33), (.150, .335)], BRASS, .004, name="Grip line")
            lathe([(.13, .52), (.152, .525), (.152, .57), (.12, .60), (.085, .615), (.05, .615)], CHROME, .012, name="Plug tail")
        j = BOXM @ Vector((sx * JX, -BD - .17, JZ))
        out = (BOXM.to_3x3() @ Vector((0, -1, 0))).normalized()
        droop = (out + Vector((.26 if side == 'synth' else -.06, 0, -.10))).normalized()
        K.place(plug.objs, aim(j, droop))
        e = j + droop * .60
        f = e + droop * .14
        if side == "voice":
            pts = [e, f, f + Vector((-.17, -.20, -.13)), (-1.62, -1.86, .20), (-2.08, -1.62, CR + .02), (-2.50, -1.15, CR + .015), (-2.98, -.72, CR + .015), (-3.6, -.55, CR + .015), (-4.6, -.7, CR + .015)]
        else:
            pts = [e, f, f + Vector((.08, -.24, -.10)), (.80, -2.04, .19), (1.34, -1.94, CR + .02), (1.92, -1.42, CR + .015), (2.50, -.95, CR + .015), (3.2, -.65, CR + .015), (4.6, -.8, CR + .015)]
        C, cs = spline(pts, .0062)
        braid(C, cs, CR)
        S, ss = spline(pts[:3], .004)                          # the spring that saves the cable
        keep = ss < .24
        sweep(S[keep], .074 + .016 * np.abs(np.sin(ss[keep] / .040 * math.pi)), SATIN, 32, "Relief")
    CABLES[side] = part.objs

# ---- the stage --------------------------------------------------------------------------------------------------------------------
prof = [(-14, 0), (3.2, 0)] + [(3.2 + 5 * math.sin(a), 5 - 5 * math.cos(a)) for a in np.linspace(.05, math.pi / 2, 30)] + [(8.2, 24)]
bm = bmesh.new()
rows = [[bm.verts.new((x, y, z)) for x in (-24, 24)] for y, z in prof]
for a, b in zip(rows, rows[1:]):
    bm.faces.new((a[0], a[1], b[1], b[0]))
K.solid("Backdrop", bm, FLOOR, 60)

mid = 2.3
STUDIO = [
    K.lamp("Key", (-6.5, -7.5, 8.5), (0, 0, 1.9), 440, (1.0, .965, .91), 4.2, 4.2, 75),
    K.lamp("Fill", (8.5, -9.0, 3.0), (0, 0, 1.6), 260, (.82, .93, 1.0), 6, 6),
    K.lamp("Edge right", (6.0, 3.4, 5.5), (0, 0, 2.4), 420, (1.0, .90, .76), .9, 5.5, 70),
    K.lamp("Edge left", (-6.2, 3.0, 4.6), (0, 0, 2.6), 300, (.78, .93, 1.0), .8, 5.5, 70),
    K.lamp("Top strip", (0, .8, 8.6), (0, 0, 2), 240, (1.0, .97, .93), 5.5, .9),
    K.lamp("Pool", (-.3, 1.5, 9.5), (-.3, 8.2, 3.0), 210, (.60, 1.0, .97), 3.0, 3.0, 80),
]
STUDIO.append(K.lamp("Card", (4.5, -10, 9.5), (0, 0, 3.2), 210, (.93, .98, 1.0), 9, 5))
STUDIO.append(K.lamp("Edge card", (7.5, 3.0, 8.5), (0, 0, 3.6), 170, (.90, 1.0, .99), 6, 6))
K.world(.20)
_t = scene.world.node_tree                                     # metal sees a brighter room than the paint does
_lp = _t.nodes.new("ShaderNodeLightPath")
WORLD = _t.nodes.new("ShaderNodeMapRange")
WORLD.inputs[3].default_value, WORLD.inputs[4].default_value = .20, 1.15
_t.links.new(_lp.outputs["Is Glossy Ray"], WORLD.inputs[0])
_t.links.new(WORLD.outputs[0], _t.nodes["Background"].inputs[1])
subjects = bpy.data.collections.new("Subjects")                # the rim lights leave the backdrop alone
for o in scene.collection.objects:
    if o.type in ("MESH", "CURVE") and not o.name.startswith("Backdrop"):
        subjects.objects.link(o)
for o in STUDIO:
    if o.name.startswith("Edge") or o.name == "Card":
        o.light_linking.receiver_collection = subjects

# the lamp's own light
def point(name, at, colour, power, size):
    bpy.ops.object.light_add(type="POINT", location=at)
    o = bpy.context.object
    o.name = name
    o.data.color, o.data.energy, o.data.shadow_soft_size = colour, power, size
    return o


AMB = K.rgb((255, 168, 58))
TEAL = K.rgb((66, 196, 212))
jewel_at = BOXM @ Vector((LX, LY, z1 + .52))
spill = point("Lamp spill", jewel_at, AMB, 0, .12)
spill.visible_glossy = False

# ---- the camera -------------------------------------------------------------------------------------------------------------------
cam = K.link(bpy.data.objects.new("Camera", bpy.data.cameras.new("Camera")))
pitch_ = math.radians(8.5)
DIST = 24.0
aim_at = Vector((-.02, 0, 1.84))
cam.location = aim_at + Vector((0, -DIST * math.cos(pitch_), DIST * math.sin(pitch_)))
cam.rotation_euler = (math.pi / 2 - pitch_, 0, 0)
cam.data.sensor_width, cam.data.clip_end = 36, 200
cam.data.lens = 36 * DIST / 6.5                               # 6.5 units across the frame
scene.camera = cam
K.gpu(scene, 48 if DRAFT else 420)
scene.cycles.adaptive_threshold = .05 if DRAFT else .006
scene.cycles.seed = 7
scale = 2 if DRAFT else 3
scene.render.resolution_x, scene.render.resolution_y, scene.render.resolution_percentage = W * scale, H * scale, 100
scene.view_settings.view_transform, scene.view_settings.look = "Standard", "None"
scene.render.image_settings.file_format = "OPEN_EXR"
scene.render.image_settings.color_depth = "32"
scene.render.image_settings.color_mode = "RGB"
bpy.context.view_layer.update()


def px(v):
    q = world_to_camera_view(scene, cam, v)
    return [round(q.x * W, 1), round((1 - q.y) * H, 1)]


def disc(M, c, r, axis):
    pts = [px(M @ (Vector(c) + (Vector((r * math.cos(a), 0, r * math.sin(a))) if axis == "y" else Vector((r * math.cos(a), r * math.sin(a), 0))))) for a in np.linspace(0, TAU, 72)]
    xs, ys = [p[0] for p in pts], [p[1] for p in pts]
    return {"x": min(xs), "y": min(ys), "w": round(max(xs) - min(xs), 1), "h": round(max(ys) - min(ys), 1)}


geo = {"size": [W, H]}
for name, x in (("jack_voice", -JX), ("jack_synth", JX)):
    c = px(BOXM @ Vector((x, -BD - .06, JZ)))
    geo[name] = {"x": c[0], "y": c[1], "ring": disc(BOXM, (x, -BD - .05, JZ), .375, "y")}
c = px(BOXM @ Vector((LX, LY, z1 + .2)))
geo["lamp"] = {"x": c[0], "y": c[1], "r": round(.2 * W / 6.5, 1)}
c = px(MICM @ Vector((0, 0, ZG + .25)))
geo["grille"] = {"x": c[0], "y": c[1], "r": round(R * W / 6.5, 1)}
corners = [px(BOXM @ Vector((a * BW, b * BD, z))) for a in (-1, 1) for b in (-1, 1) for z in (FOOT, z1)]
geo["box"] = {"x": min(q[0] for q in corners), "y": min(q[1] for q in corners), "x1": max(q[0] for q in corners), "y1": max(q[1] for q in corners)}
(HERE / "geometry.json").write_text(json.dumps(geo, indent=1))

power0 = [o.data.energy for o in STUDIO]
for job in JOBS:
    side, what = job.split("_")
    for k, objs in CABLES.items():
        for o in objs:
            o.hide_render = k != side
    on = what == "glow"
    for o, e in zip(STUDIO, power0):
        o.data.energy = 0 if on else e
        o.hide_render = on
    WORLD.inputs[3].default_value, WORLD.inputs[4].default_value = (0, 0) if on else (.20, 1.15)
    col = AMB if side == "voice" else TEAL
    light_up(BULB, col, 5 if on else 0)
    light_up(INSIDE, K.rgb((255, 170, 62)), 0)
    INSIDE_LEVEL.node.inputs[1].default_value = 3.2 if on and side == "voice" else 0
    spill.data.color, spill.data.energy, spill.hide_render = col, (7.0 if on else 0), not on
    f = WORK / (job + ".exr")
    scene.render.filepath = str(f)
    bpy.ops.render.render(write_still=True)
    im = bpy.data.images.load(str(f))
    im.colorspace_settings.name = "Non-Color"
    a = np.empty(W * scale * H * scale * im.channels, np.float32)
    im.pixels.foreach_get(a)
    a = np.minimum(a.reshape(H * scale, W * scale, -1)[::-1, :, :3], 6.0)
    np.save(WORK / (job + ".npy"), a.reshape(H, scale, W, scale, 3).mean((1, 3)))
    f.unlink()
print("DONE", geo)
