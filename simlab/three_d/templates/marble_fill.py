"""Marble fill: a slim heart-shaped glass case fills through a spout at its top: first ONE marble,
then 10, then 100... then gold marbles pour until the heart is full to the brim. Real ball
physics in the plane of the case (C engine), replayed in Blender."""
import functools
import json
import math

NAME = "marble_fill"
DIRECT = True
FPS = 30
G = 9810.0
R = 10.0
SHAPES = ["heart", "circle", "drop", "star"]


def sample_params(rng):
    return {"shape": str(rng.choice(["jar", "vase", "bulb"])), "seed": int(rng.integers(1 << 30)),
            "hue0": float(rng.random()), "glass": bool(rng.random() < 0.6), "bg": str(rng.choice(["#d9d9de", "#1b1c22", "#efe7dc", "#e9b8cf"])),
            "side": float(rng.uniform(-0.3, 0.3))}


def outline(shape, n=60):
    """Open container profile (mm, z up), left rim -> bottom -> right rim. Returns (pts, rim_z)."""
    H = 700.0
    zs = [H * (1 - k / n) for k in range(n + 1)]
    if shape == "jar":
        half = lambda z: 260.0
    elif shape == "vase":
        half = lambda z: 150 + 140 * math.sin(math.pi * min(1, z / H) * 0.95) ** 1.3
    else:  # bulb: round belly, narrow neck
        half = lambda z: 120 + 200 * max(0.0, math.sin(math.pi * min(1, z / (H * 0.8)))) if z < H * 0.8 else 120
    left = [(-half(z), z + 40) for z in zs]
    # rounded bottom corners
    bot = []
    hb = half(0)
    for k in range(1, 9):
        a = math.pi / 2 * k / 9
        bot.append((-hb + 40 * (1 - math.cos(a)) - 0, 40 - 0))
    right = [(half(z), z + 40) for z in reversed(zs)]
    pts = left + right
    return pts, H + 40


@functools.lru_cache(maxsize=4)
def _sim(key):
    import numpy as np
    from simlab.common.phys2d import World, polyline_caps
    P = json.loads(key)
    rng = np.random.default_rng(P["seed"])
    pts, ztop = outline(P["shape"])
    zmin = min(p[1] for p in pts)
    pts = [(x, z - zmin + 40) for x, z in pts]
    top = ztop - zmin + 40
    w = World(gravity=(0, G), e_ball=0.12, mu_ball=0.25, damping=0.06, cap=1400)
    w.bounds = None
    w.set_walls(polyline_caps([(x, -z) for x, z in pts], 6), e=0.25, f=0.12)
    w.ev_min = 300
    # waves: 1, 10, 100, then gold until full
    waves = [(1.0, 1, 0), (3.0, 10, 1), (5.8, 100, 2), (10.5, 2000, 3)]
    sched = []
    for (t0, n, wv) in waves:
        rate = {1: 1, 10: 8, 100: 45, 2000: 70}[n]
        for q in range(n):
            sched.append((t0 + q / rate, wv))
    wave = []
    qi = 0
    dt = 1 / 60
    t = 0.0
    track, events = [], []
    full_t = None
    last_tick = -1
    while t < 60:
        while qi < len(sched) and sched[qi][0] <= t and full_t is None:
            i = w.add(rng.uniform(-10, 10), -(top + 70), R, vy=1000.0)[0]
            wave.append(sched[qi][1])
            qi += 1
        ev = w.step(dt, substeps=6, iters=4)
        for (a, kind, b, sp) in ev[:2]:
            if sp > 500 and t - last_tick > 0.03:
                last_tick = t
                events.append({"t": t, "kind": "glass" if P["glass"] else "tick", "intensity": min(.35, sp / 6000), "pitch": 1700.0 + 300 * rng.random()})
        # full: a resting marble reaches the inlet
        if full_t is None and w.n > 200:
            a = w.alive()
            sp = np.hypot(w.vx[a], w.vy[a])
            z = -w.y[a]
            inside = _inside(pts, w.x[a], z)
            rest = (sp < 80) & (z < top) & inside
            if rest.sum() > 50 and np.percentile(z[rest], 99) > top - 5 * R:
                full_t = t
                for q in range(5):
                    events.append({"t": t + .1 + q * .15, "kind": "note", "timbre": "bell", "intensity": .6, "pitch": 523.25 * 2 ** (q * 2 / 12)})
        t += dt
        if int(round(t * 60)) % 2 == 0:
            track.append(np.c_[w.x[: w.n], -w.y[: w.n]].astype(np.float32).copy())
        if full_t is not None and t > full_t + 2.5:
            break
    n = w.n
    T = np.zeros((len(track), n, 2), np.float32)
    A = np.zeros((len(track), n), bool)
    for f, p in enumerate(track):
        T[f, : len(p)] = p
        A[f, : len(p)] = p[:, 1] > 30            # anything that bounced out and fell is gone
    for (t0, n_, wv) in waves:
        events.append({"t": t0, "kind": "whoosh", "intensity": .2 + .1 * wv})
    return {"track": T, "alive": A, "wave": wave, "pts": pts, "top": top, "full_t": full_t, "events": events,
            "frames": len(track), "wave_t": [w_[0] for w_ in waves]}


def _inside(pts, x, z):
    import numpy as np
    P_ = np.array(pts + [pts[0]])
    ins = np.zeros(len(x), bool)
    for k in range(len(P_) - 1):
        x0, z0 = P_[k]
        x1, z1 = P_[k + 1]
        c = ((z0 > z) != (z1 > z)) & (x < (x1 - x0) * (z - z0) / (z1 - z0 + 1e-12) + x0)
        ins ^= c
    return ins


def simulate(P):
    return _sim(json.dumps(P, sort_keys=True))


def plan(P):
    return [{"frames": simulate(P)["frames"], "label": "", "sub": "", "single": True}]


def quality(P):
    s = simulate(P)
    return s["full_t"] is not None and 15 < s["full_t"] < 45


def facts(P):
    s = simulate(P)
    return {"marbles": len(s["wave"]), "shape": P["shape"], "topic": "marble fill"}


def hud(P, shot, t):
    s = simulate(P)
    f = min(s["frames"] - 1, int(t * FPS))
    n = int(s["alive"][f].sum())
    wv = sum(1 for x in s["wave_t"] if x <= t)
    sub = ["", "1 marble", "then 10", "then 100", "then GOLD until it's full"][wv]
    return [(f"Filling a {P['shape']} with marbles", 200, 62), (sub, 300, 54), (f"{n:,} marbles", 1770, 56)]


def build(P, shot, quality):
    import bpy
    import colorsys
    import numpy as np
    from simlab.three_d import anim, bl, kit
    s = simulate(P)
    bl.reset(frames=shot["frames"], samples=28, quality=quality)
    dark = P["bg"] == "#1b1c22"
    bl.studio(P["bg"], light="dramatic" if dark else "soft")
    mm = 0.001
    srcs = []
    for wv in range(4):
        src = anim.sphere_mesh(f"mf{wv}", R * mm, seg=24)
        if wv == 3:
            bl.assign(src, bl.textured("mgold", "gold"))
        else:
            r, g, b = colorsys.hsv_to_rgb((P["hue0"] + wv * .3) % 1, .7, .95)
            hx = "#%02x%02x%02x" % (int(r * 255), int(g * 255), int(b * 255))
            bl.assign(src, bl.glass_material(f"mw{wv}", tint=hx, edge="#ffffff", density=14.0) if P["glass"] else bl.material(f"mw{wv}", hx, "glossy"))
        srcs.append(src)
    objs = []
    for i, wv in enumerate(s["wave"]):
        o = srcs[wv].copy()
        o.name = f"mm{i}"
        bpy.context.scene.collection.objects.link(o)
        objs.append(o)
    for src in srcs:
        src.hide_render = True
    T = s["track"]
    track = np.zeros((T.shape[0], T.shape[1], 3), np.float32)
    track[..., 0] = T[..., 0] * mm
    track[..., 2] = T[..., 1] * mm
    anim.drive(objs, track, alive=s["alive"])
    # case: outline walls + front/back glass panes cut to a bounding rectangle
    glass = bl.glass_material("case", tint="#f4f8ff", edge="#bcd3ff", density=1.5)
    rim = bl.material("rim", "#e8b04a", "metal", rough=.2)
    dep = (2 * R + 6) * mm
    pts = s["pts"]
    for k in range(len(pts) - 1):
        (x0, z0), (x1, z1) = pts[k], pts[k + 1]
        L = math.hypot(x1 - x0, z1 - z0)
        o = bl.box("rim", ((L + 4) * mm, dep + 0.008, 10 * mm), ((x0 + x1) / 2 * mm, 0, (z0 + z1) / 2 * mm))
        o.rotation_euler = (0, -math.atan2(z1 - z0, x1 - x0), 0)
        bl.assign(o, rim)
    xs = [p[0] for p in pts]
    zs = [p[1] for p in pts]
    for y in (-dep / 2 - 0.004, dep / 2 + 0.004):
        o = bl.box("pane", ((max(xs) - min(xs)) * mm + 0.03, 0.004, (max(zs) - min(zs)) * mm + 0.03),
                   (0, y, (max(zs) + min(zs)) / 2 * mm), bevel=0.003)
        bl.assign(o, glass)
    kit.frame(min(xs) * mm - 0.05, max(xs) * mm + 0.05, 0.0, (s["top"] + 120) * mm, lens=50, side=P["side"] * 0.4, tilt=0.05, text_room=0.2)
    anim.no_motion_blur()
    return {"track": [], "events": s["events"]}
