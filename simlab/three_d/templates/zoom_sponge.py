"""Infinite zoom: the camera falls forever into the corner of a Menger sponge. The sponge is the
same at every scale, so after one zoom step (x3) the frame is identical to the first one and the
video loops perfectly, several times. Colours drift through the levels as you fall. Procedural,
no physics; one period is rendered and played back `repeat` times."""
import math

NAME = "zoom_sponge"
DIRECT = True
FPS = 30
K = 3.0                   # zoom factor per period (the sponge's self-similarity)
DEPTH = 5                 # nested levels toward the corner (the deepest is sub-pixel)
LOCAL = 2                 # sponge level inside each of the 19 side cubes


def sample_params(rng):
    return {"period": float(rng.uniform(3.2, 4.2)), "repeat": int(rng.choice([4, 5])), "hue0": float(rng.random()),
            "hue_step": float(rng.choice([0.08, 0.12, 0.18])), "bg": str(rng.choice(["#0d0e14", "#14121c", "#e9e6df", "#0d0e14"])),
            "look": str(rng.choice(["ceramic", "glossy", "metal"])), "spin": float(rng.choice([0.0, 0.0, 1.0])),
            "corner": int(rng.integers(4))}


def plan(P):
    n = int(round(P["period"] * FPS))
    return [{"frames": n, "label": "", "sub": "", "single": True, "repeat": P["repeat"]}]


def hud(P, shot, t):
    return [("Infinite zoom", 200, 76), ("It never ends", 296, 50)]


def facts(P):
    return {"topic": "infinite zoom", "loops": P["repeat"], "seconds": round(P["period"] * P["repeat"], 1),
            "shape": "Menger sponge"}


def _sponge_cells(level):
    """Unit-cube cells (ix, iy, iz, size) of a level-n Menger sponge on [0,1]^3."""
    cells = [(0.0, 0.0, 0.0, 1.0)]
    for _ in range(level):
        nxt = []
        for (x, y, z, s) in cells:
            t = s / 3
            for i in range(3):
                for j in range(3):
                    for k in range(3):
                        if (i == 1) + (j == 1) + (k == 1) >= 2:
                            continue
                        nxt.append((x + i * t, y + j * t, z + k * t, t))
        cells = nxt
    return cells


def _levels():
    """Cubes grouped by zoom level n: the corner (0,0,0) subcube of level n is level n+1."""
    groups = []
    side = _sponge_cells(LOCAL)
    for n in range(-2, DEPTH):          # two outer levels so the frame is full at the start too
        s = K ** (-n)
        cubes = []
        t = s / 3
        for i in range(3):
            for j in range(3):
                for k in range(3):
                    if (i == 1) + (j == 1) + (k == 1) >= 2 or (i, j, k) == (0, 0, 0):
                        continue
                    for (x, y, z, c) in side:
                        cubes.append((i * t + x * t, j * t + y * t, k * t + z * t, c * t))
        groups.append(cubes)
    return groups


def _mesh(name, cubes):
    import bpy
    import numpy as np
    n = len(cubes)
    base = np.array([[0, 0, 0], [1, 0, 0], [1, 1, 0], [0, 1, 0], [0, 0, 1], [1, 0, 1], [1, 1, 1], [0, 1, 1]], float)
    faces0 = np.array([[0, 3, 2, 1], [4, 5, 6, 7], [0, 1, 5, 4], [1, 2, 6, 5], [2, 3, 7, 6], [3, 0, 4, 7]])
    c = np.array(cubes, float)
    g = 0.04                                      # a hairline gap between cubes reads as grooves
    verts = (c[:, None, :3] + c[:, None, 3:4] * g / 2) + base[None] * (c[:, None, 3:4] * (1 - g))
    faces = (faces0[None] + 8 * np.arange(n)[:, None, None]).reshape(-1, 4)
    me = bpy.data.meshes.new(name)
    me.from_pydata(verts.reshape(-1, 3).tolist(), [], faces.tolist())
    me.update()
    o = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(o)
    return o


def build(P, shot, quality):
    import colorsys
    import bpy
    from simlab.three_d import bl
    F = shot["frames"]
    bl.reset(frames=F, samples=24, quality=quality)
    dark = P["bg"] != "#e9e6df"
    bl.studio(P["bg"], light="soft", world_strength=0.9)
    # the ground plane of the studio would cut through the zoom: hide it
    for o in list(bpy.context.scene.objects):
        if o.type == "MESH":
            o.hide_render = True
    kind = {"ceramic": "ceramic", "glossy": "glossy", "metal": "metal"}[P["look"]]
    mat = bl.material("sponge", "#ffffff", kind if kind != "metal" else "glossy", use_object_color=True)
    root = bpy.data.objects.new("root", None)
    bpy.context.scene.collection.objects.link(root)
    objs = []
    for n, cubes in zip(range(-2, DEPTH), _levels()):
        o = _mesh(f"lvl{n}", cubes)
        bl.assign(o, mat)
        o.parent = root
        objs.append(o)
    # mirror toward the chosen corner so the variations differ
    cx, cy = [(P["corner"] >> b) & 1 for b in range(2)]
    cz = 1                                       # corner on top, so the camera looks down into it
    root.scale = (-1 if cx else 1, -1 if cy else 1, -1 if cz else 1)
    sgn = root.scale[:]

    def col(n_eff):
        h = (P["hue0"] + P["hue_step"] * n_eff) % 1.0
        r, g, b = colorsys.hsv_to_rgb(h, 0.7, 0.95)
        return (r ** 2.2, g ** 2.2, b ** 2.2, 1.0)

    def apply(scene, *a):
        f = scene.frame_current + scene.frame_subframe - 1
        u = f / F                                        # 0..1 within the period (no wrap: motion blur stays smooth)
        z = K ** u
        root.scale = (sgn[0] * z, sgn[1] * z, sgn[2] * z)
        # a third of a turn about the corner's diagonal per period: the sponge maps onto itself
        ang = P["spin"] * 2 * math.pi / 3 * u
        root.rotation_mode = "AXIS_ANGLE"
        root.rotation_axis_angle = (ang, sgn[0] / 3 ** .5, sgn[1] / 3 ** .5, sgn[2] / 3 ** .5)
        for n, o in zip(range(-2, DEPTH), objs):
            o.color = col(n - u)

    bpy.app.handlers.frame_change_pre.clear()
    bpy.app.handlers.frame_change_pre.append(apply)
    apply(bpy.context.scene)
    # camera: looks into the corner along the diagonal, from outside the sponge
    d = 0.55
    cam_dir = (sgn[0] * -1, sgn[1] * -1, sgn[2] * -1)
    loc = tuple(cam_dir[q] * d * (1.0 if q < 2 else 0.8) for q in range(3))
    tgt = tuple(sgn[q] * 0.012 for q in range(3))
    cam = bl.camera(loc, tgt, lens=28)
    cam.data.clip_start = 0.0005
    events = [{"t": 0.0, "kind": "whoosh", "intensity": 0.35},
              {"t": 0.02, "kind": "note", "timbre": "bell", "intensity": 0.35, "pitch": 392.0}]
    for q in range(4):
        events.append({"t": P["period"] * q / 4, "kind": "note", "timbre": "soft", "intensity": 0.3,
                       "pitch": [196.0, 246.94, 293.66, 392.0][q]})
    return {"track": [], "events": events}
