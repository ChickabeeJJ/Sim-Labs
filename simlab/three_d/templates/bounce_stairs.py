"""Bounciness 0% to 100%, side by side: one ball per lane drops onto the same landing and goes
down the same staircase, all at once. 0% rolls step by step, 100% keeps every bit of its energy and
bounces higher with every step.

Rewritten 2026-12-19 (owner: "needs more visible change, 0 bounce is roll"). The old version ran
one Bullet ball per stage: each ball skimmed off the ramp at speed and took nearly the same
path for every bounciness, so the five stages looked alike. Now the motion is computed in
Python (gravity, restitution e on the normal of every contact, step corners as round contacts
so a rolling ball tips over each edge) and replayed in Blender, so the difference is exact.
"""
import functools
import json
import math

NAME = "bounce_stairs"
DIRECT = True
FPS = 30
G = 9.81
R = 0.11                 # ball radius (m)
LANE = 0.44              # lane spacing (m)
LAND = 0.9               # length of the landing before the first step
FLOOR_RUN = 2.6          # floor after the last step
SUB = 16                 # physics substeps per frame
RAINBOW = ["#ff2a3a", "#ff8a00", "#ffd400", "#22d14a", "#1f8bff", "#8a3dff"]


def sample_params(rng):
    from simlab.three_d import kit
    sets = [[0, 25, 50, 75, 100], [0, 20, 40, 60, 80, 100], [0, 50, 90, 99, 100], [0, 30, 60, 90, 100]]
    return {"levels": sets[int(rng.integers(len(sets)))], "pal": kit.pal_param(rng), "steps": int(rng.integers(5, 8)),
            "step_h": float(rng.uniform(0.2, 0.28)), "step_w": float(rng.uniform(0.42, 0.55)),
            "v0": float(rng.uniform(0.45, 0.7)), "side": float(rng.uniform(-0.3, 0.3)), "drop": float(rng.uniform(0.9, 1.2))}


def _geom(P):
    n, h, w = P["steps"], P["step_h"], P["step_w"]
    top = n * h
    return n, h, w, top


def _surface(P, x):
    n, h, w, top = _geom(P)
    if x < 0:
        return top
    k = int(x // w)
    return top - (k + 1) * h if k < n else 0.0


def _cam(P):
    """Camera (location, target, lens): from the bottom of the stairs, looking up them."""
    n, h, w, top = _geom(P)
    end_x = n * w + FLOOR_RUN
    return (P["side"] * 3.0, -(end_x + 0.6), top + 1.3), (0.0, -n * w * 0.4, top * 0.75), 30.0


def _visible(P, pt, margin=0.04):
    """Is a world point inside the 9:16 frame (pinhole, 36 mm on the long side like Blender's AUTO fit)?"""
    loc, tgt, lens = _cam(P)
    f = [tgt[i] - loc[i] for i in range(3)]
    fl = math.sqrt(sum(c * c for c in f))
    f = [c / fl for c in f]
    r = [f[1], -f[0], 0.0]                       # right = forward x up(0,0,1)
    rl = math.sqrt(r[0] ** 2 + r[1] ** 2) or 1.0
    r = [c / rl for c in r]
    u = [r[1] * f[2] - r[2] * f[1], r[2] * f[0] - r[0] * f[2], r[0] * f[1] - r[1] * f[0]]
    d = [pt[i] - loc[i] for i in range(3)]
    z = sum(d[i] * f[i] for i in range(3))
    if z <= 0:
        return False
    half_v = 18.0 / lens                          # tan(half vertical fov): 36 mm sensor on the 16 side
    half_h = half_v * 9 / 16
    x = sum(d[i] * r[i] for i in range(3)) / z
    y = sum(d[i] * u[i] for i in range(3)) / z
    return abs(x) < half_h * (1 - margin) and abs(y) < half_v * (1 - margin)


def _ground(P, x):
    """Height of the ball centre resting at x, and the contact normal (flat or a step corner)."""
    n, h, w, top = _geom(P)
    best, nrm = _surface(P, x) + R, (0.0, 1.0)
    for k in range(n + 1):
        xe = k * w                                   # edge between surface left and right of xe
        dx = x - xe
        if abs(dx) < R:
            hz = _surface(P, xe - 1e-6)              # the higher side (stairs go down)
            z = hz + math.sqrt(R * R - dx * dx)
            if z > best:
                best, nrm = z, (dx / R, (z - hz) / R)
    return best, nrm


@functools.lru_cache(maxsize=8)
def _sim(key):
    P = json.loads(key)
    n, h, w, top = _geom(P)
    end_x = n * w + FLOOR_RUN
    lanes = []
    max_f = 15 * FPS
    for lv in P["levels"]:
        e = lv / 100.0
        x, z, vx, vz = -LAND * 0.55, top + R + P["drop"], P["v0"], 0.0
        ang = 0.0
        tr, hits, done_f = [], [], None
        dt = 1 / (FPS * SUB)
        y_lane = -(len(P["levels"]) - 1) * LANE / 2 + len(lanes) * LANE
        seen = False
        for f in range(max_f):
            for _ in range(SUB):
                vz -= G * dt
                x += vx * dt
                z += vz * dt
                gz, (nx, nz) = _ground(P, x)
                if z < gz:
                    z = gz
                    vn = vx * nx + vz * nz
                    if vn < 0:
                        imp = -vn
                        vx -= (1 + e) * vn * nx
                        vz -= (1 + e) * vn * nz
                        if imp > 0.35:
                            hits.append((f / FPS, imp))
                    # rolling: settle tiny hops, a little rolling resistance
                    if abs(vz) < 0.12 and nz > 0.99:
                        vz = 0.0
                        vx *= 1 - 0.15 * dt
                ang += vx * dt / R
            tr.append((x, z, ang))
            vis = _visible(P, (y_lane, -x, z))
            seen = seen or vis
            if done_f is None and ((seen and not vis and x > 0) or x > end_x):   # left the frame for good
                done_f = f
        lanes.append({"track": tr, "hits": hits, "done": done_f, "e": e})
    finish = max((ln["done"] or max_f) for ln in lanes)
    frames = min(max_f, finish + int(0.5 * FPS))
    for ln in lanes:
        ln["track"] = ln["track"][:frames]
    return {"lanes": lanes, "frames": frames, "end_x": end_x}


def simulate(P):
    return _sim(json.dumps(P, sort_keys=True))


def plan(P):
    return [{"frames": simulate(P)["frames"], "label": "", "sub": "", "single": True}]


def quality(P):
    return simulate(P)["frames"] < 14 * FPS


def facts(P):
    s = simulate(P)
    order = sorted(range(len(P["levels"])), key=lambda i: s["lanes"][i]["done"] or 10 ** 6)
    return {"stages": [f"{lv}% bounce" for lv in P["levels"]], "topic": "bounciness",
            "first_down": f"{P['levels'][order[0]]}%"}


def hud(P, shot, t):
    return [("Same drop, different bounce", 230, 64), ("0% rolls... 100% never loses energy", 315, 42)]


def _label(text, loc, mat, size=0.16):
    import bpy
    bpy.ops.object.text_add(location=loc)
    o = bpy.context.active_object
    o.data.body = text
    o.data.align_x = "CENTER"
    o.data.size = size
    o.data.extrude = 0.012
    o.rotation_euler = (math.radians(75), 0, 0)                      # faces the camera (-y)
    o.data.materials.append(mat)
    return o


def build(P, shot, quality):
    import bpy
    from simlab.three_d import anim, bl, kit
    s = simulate(P)
    pal = kit.setup(P, shot, quality, samples=14)
    n, h, w, top = _geom(P)
    L = len(P["levels"])
    depth = L * LANE + 0.3
    y0 = -(L - 1) * LANE / 2
    m = kit.mat_for(pal, 5, "plastic", "st") if not pal.get("metal") else bl.textured("st", "concrete")
    # landing + steps (each a box from the floor up)
    # the stairs run along -y (towards the camera), lanes side by side along x, so the studio's
    # back wall sits behind them
    o = bl.box("landing", (depth, LAND, top), (0, LAND / 2, top / 2), bevel=0.008)
    bl.assign(o, m)
    for k in range(n):
        hk = top - (k + 1) * h
        if hk <= 0.001:
            continue
        o = bl.box(f"step{k}", (depth, w, hk), (0, -(k * w + w / 2), hk / 2), bevel=0.008)
        bl.assign(o, m)
    # lane lines on the landing and a label per lane
    white = bl.material("label", "#ffffff", "plastic", vivid=False)
    balls = []
    for i, lv in enumerate(P["levels"]):
        y = y0 + i * LANE
        o = bl.box(f"lane{i}", (0.012, LAND * 0.9, 0.004), (y + LANE / 2, LAND / 2, top + 0.002))
        bl.assign(o, white)
        _label(f"{lv}%", (y, LAND - 0.12, top + 0.02), white, size=0.2)
        b = kit.sphere(R, (y, 0, top + R), f"ball{i}", seg=48)
        bl.assign(b, bl.material(f"ball{i}", RAINBOW[round(i * (len(RAINBOW) - 1) / max(1, L - 1))], "glossy"))
        balls.append(b)
    import numpy as np
    F = s["frames"]
    track = np.zeros((F, L, 3), np.float32)
    rot = np.zeros((F, L, 3), np.float32)
    for i, ln in enumerate(s["lanes"]):
        tr = ln["track"]
        for f in range(F):
            x, z, a = tr[min(f, len(tr) - 1)]
            track[f, i] = (y0 + i * LANE, -x, z)
            rot[f, i] = (-a, 0.0, 0.0)
    anim.drive(balls, track, rot=rot)
    # from the bottom of the stairs, a little to the side: the lanes sit side by side and the
    # balls come down towards the camera
    loc, tgt, lens = _cam(P)
    kit.cam(loc, tgt, lens=lens)
    events = []
    for i, ln in enumerate(s["lanes"]):
        for (t, imp) in ln["hits"]:
            events.append({"t": t, "kind": "rubber" if ln["e"] > 0.4 else "thud", "intensity": min(1.0, imp / 6),
                           "pan": (i - (L - 1) / 2) / L, "gain": 0.6})
    return {"track": [], "events": events}
