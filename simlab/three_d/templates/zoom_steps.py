"""Infinite block zoom: a spiral staircase of big stone and wood slabs that winds down into a
point. A new, smaller block drops into the empty slot at the centre, the camera sinks after it,
and every block grows into the place of the one before. Four materials take turns (white marble,
oak, terracotta, teal slate), so after four blocks the frame is identical and the video loops
perfectly, several times. Our own take on the "satisfying infinite block zoom" format
(TheBlenderBros-style, Dec 2026) with richer colours and textures. Procedural, no physics."""
import math

NAME = "zoom_steps"
DIRECT = True
FPS = 30
PHI = (1 + 5 ** 0.5) / 2
R = 1 / PHI               # each block is 0.618x the one before (golden spiral of squares)
H = 1.6                   # slab thickness relative to its side
PZ = 0.22                 # each block's top sits 0.22 x its size below the next (a tower that
                          # rises into the centre, so bigger blocks never shade the ones in view)
M_SHOW, M_LAND = 3.0, 2.45   # a block passes above the camera at m = 3 and lands at m = 2.45
CAM_D = 1.45              # camera height above the centre point
DROP_FROM = PZ + CAM_D + 0.6
LOOKS = {
    "classic": [("marble", "#f3f1ec", "#7b7771"), ("wood", "#d9a66b", "#9a6233"),
                ("terracotta", "#df8a5e", "#a9542f"), ("slate", "#3f6370", "#263f48")],
    "warm": [("marble", "#f6efe6", "#8f7f72"), ("wood", "#c98b52", "#7d4a22"),
             ("terracotta", "#e9a46a", "#b4643a"), ("slate", "#55606b", "#2f3740")],
    "candy": [("marble", "#fbeff4", "#b58aa0"), ("wood", "#e8b07a", "#a56b3a"),
              ("terracotta", "#ff9f80", "#c9624b"), ("slate", "#5fa3a8", "#36707a")],
}


def sample_params(rng):
    return {"step_s": float(rng.uniform(1.9, 2.4)), "repeat": 3, "look": str(rng.choice(sorted(LOOKS))),
            "turn": int(rng.choice([-1, 1])), "cam_az": float(rng.uniform(-0.5, 0.5)),
            "bg": str(rng.choice(["#cfc8bf", "#bfc6cc", "#d8cfc4"]))}


def period(P):
    return 4 * P["step_s"]


def plan(P):
    return [{"frames": int(round(period(P) * FPS)), "label": "", "sub": "", "single": True, "repeat": P["repeat"]}]


def hud(P, shot, t):
    return []                         # loop videos carry no on-screen text


def facts(P):
    return {"topic": "infinite zoom", "loops": P["repeat"], "seconds": round(period(P) * P["repeat"], 1),
            "shape": "block spiral", "look": P["look"]}


def _spiral(sign):
    """Fixed point P (x, y) and complex step a of the golden spiral of squares."""
    c0 = complex(0.5, 0.5)
    c1 = complex(1 + (PHI - 1) / 2, 1 - (PHI - 1) / 2)
    s2 = 2 - PHI
    c2 = complex(PHI - s2 / 2, s2 / 2)
    a = (c2 - c1) / (c1 - c0)
    p = (c1 - a * c0) / (1 - a)
    if sign < 0:                       # mirrored spiral
        return complex(-p.real, p.imag), a.conjugate()
    return p, a


def build(P, shot, quality):
    import bpy
    from simlab.three_d import bl
    F = shot["frames"]
    bl.reset(frames=F, samples=28, quality=quality)
    bl.studio(P["bg"], light="soft", world_strength=0.8)
    for o in list(bpy.context.scene.objects):
        if o.type == "MESH":
            o.hide_render = True
    sign = P["turn"]
    p, a = _spiral(sign)
    theta = math.atan2(a.imag, a.real)                  # about -90 deg per block
    mats = []
    for i, (kind, base, vein) in enumerate(LOOKS[P["look"]]):
        if kind == "wood":
            mats.append(bl.wood_material(f"m{i}", base, vein, scale=1.2, rough=0.38))
        else:
            mats.append(bl.stone_material(f"m{i}", base=base, vein=vein, kind=kind,
                                          scale=0.55 if kind == "marble" else 1.0, rough=0.2 if kind == "marble" else 0.5))
    # unit slab = block 0: the square [0,1]^2 (x mirrored for the other turn), top at z = 0
    x0, x1 = (0.0, 1.0) if sign > 0 else (-1.0, 0.0)
    g = 0.006
    slab = bl.box("slab", (1 - 2 * g, 1 - 2 * g, H), ((x0 + x1) / 2, 0.5, -H / 2), bevel=0.012)
    bpy.context.view_layer.objects.active = slab
    bpy.ops.object.transform_apply(location=True, rotation=False, scale=False)   # origin at block 0's frame
    bl.assign(slab, mats[0])
    blocks = []
    for n in range(-8, 10):
        o = slab.copy()
        o.data = slab.data
        bpy.context.scene.collection.objects.link(o)
        o.material_slots[0].link = "OBJECT"
        o.material_slots[0].material = mats[n % 4]
        o.rotation_mode = "XYZ"
        blocks.append((n, o))
    slab.hide_render = True
    slab.hide_viewport = True
    step_f = F / 4

    def place(o, m):
        s = R ** m
        ang = theta * m
        c, si = math.cos(ang), math.sin(ang)
        # world = P + s*Rot(ang)*(x - P)  (z: PZ + s*(z - PZ))
        px, py = p.real, p.imag
        lx = px - s * (c * px - si * py)
        ly = py - s * (si * px + c * py)
        lz = PZ - s * PZ
        # the newest block falls into its slot from above the camera (out of frame), so it
        # never pops into view; blocks still waiting hang ever higher and smaller
        if m > M_LAND:
            w = (m - M_LAND) / (M_SHOW - M_LAND)        # 1 = above the camera, 0 = landed
            lz += (DROP_FROM - lz) * w ** 2
        else:
            k = (M_LAND - m) / 0.35
            if 0 <= k < 1:
                lz += s * 0.05 * math.sin(math.pi * k) * (1 - k)
        o.location = (lx, ly, lz)
        o.rotation_euler = (0, 0, ang)
        o.scale = (s, s, s)

    def apply(scene, *args):
        f = scene.frame_current + scene.frame_subframe - 1
        tau = f / step_f
        for n, o in blocks:
            m = n - tau
            # hide blocks that have not appeared yet, and huge ones far outside the frame
            if m > 7.0 or m < -7.5:
                o.location = (0, 0, -500)
                continue
            place(o, m)

    bpy.app.handlers.frame_change_pre.clear()
    bpy.app.handlers.frame_change_pre.append(apply)
    apply(bpy.context.scene)
    # camera: high angle over the spiral's centre, framing about two blocks
    cx, cy = p.real, p.imag
    d = CAM_D
    az = -math.pi / 2 + P["cam_az"]
    loc = (cx + d * 0.55 * math.cos(az), cy + d * 0.55 * math.sin(az), PZ + d)
    cam = bl.camera(loc, (cx, cy, PZ + 0.05), lens=30)
    cam.data.clip_start = 0.002
    events = []
    for q in range(4):
        # block n lands when m = n - tau = M_LAND
        t_land = ((q + 4 - M_LAND) % 4) * P["step_s"]
        kind = ["thud", "wood", "thud", "thud"][q]
        events.append({"t": t_land, "kind": kind, "intensity": 0.7, "pitch": 260.0 + 40 * q})
        events.append({"t": t_land + 0.04, "kind": "note", "timbre": "soft", "intensity": 0.25,
                       "pitch": [261.63, 329.63, 392.0, 523.25][q]})
    return {"track": [], "events": events}
