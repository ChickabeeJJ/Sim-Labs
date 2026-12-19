"""1 bounce = 2 balls, in 3D: one glossy ball drops into a slim glass case shaped like a heart,
star, gem... Every hard bounce off the wall spawns a copy, until the shape is packed full; then a
rainbow wave sweeps the finished mosaic. Recreates the "1 Bounce = 2 Balls: how fast can they fill
the X?" format (satisfyingphysicssimulation, 257K views, Nov 2026) as a 3D render. Real ball
physics in the plane of the case (C engine), replayed in Blender."""
import functools
import json
import math

NAME = "multiply_shape"
DIRECT = True
FPS = 30
G = 9810.0
R = 11.0                 # ball radius (mm)
S = 340.0                # shape half-size (mm)
SHAPES = {"heart": "heart", "star": "star", "gem": "gem", "drop": "drop", "house": "house", "bolt": "lightning bolt",
          "moon": "moon"}
EMOJI = {"heart": "❤️", "star": "⭐", "gem": "\U0001F48E", "drop": "\U0001F4A7", "house": "\U0001F3E0", "bolt": "⚡",
         "moon": "\U0001F319"}


def sample_params(rng):
    return {"shape": str(rng.choice(sorted(SHAPES))), "seed": int(rng.integers(1 << 30)), "hue0": float(rng.random()),
            "spread": float(rng.uniform(0.5, 1.0)), "bg": str(rng.choice(["#d9d9de", "#1b1c22", "#efe7dc", "#1b1c22", "#e9b8cf"])),
            "side": float(rng.uniform(-0.3, 0.3)), "vmin": float(rng.uniform(380, 520))}


def outline(shape, n=120):
    """Closed outline in mm (x right, z up), centred at (0, S + 60)."""
    t = [2 * math.pi * k / n for k in range(n)]
    if shape == "heart":
        p = [(16 * math.sin(a) ** 3, 13 * math.cos(a) - 5 * math.cos(2 * a) - 2 * math.cos(3 * a) - math.cos(4 * a)) for a in t]
        p = [(x / 17.0, (y - 1.5) / 17.0) for x, y in p]
    elif shape == "star":
        p = []
        for k in range(10):
            a = k * math.pi / 5 + math.pi / 2
            r = 1.0 if k % 2 == 0 else 0.45
            p.append((r * math.cos(a), r * math.sin(a) - 0.08))
    elif shape == "gem":
        p = [(-0.95, 0.3), (-0.5, 0.8), (0.5, 0.8), (0.95, 0.3), (0, -0.95)]
    elif shape == "drop":
        p = []
        for k in range(n):
            a = 2 * math.pi * k / n
            # teardrop: round bottom, point on top
            p.append((0.7 * math.sin(a) * math.sin(a / 2) ** 1.2, -math.cos(a) * 0.95))
    elif shape == "house":
        p = [(-0.62, -0.9), (0.62, -0.9), (0.62, 0.1), (0.78, 0.1), (0, 0.88), (-0.78, 0.1), (-0.62, 0.1)]
    elif shape == "bolt":
        p = [(0.35, 1.0), (-0.55, -0.1), (-0.05, -0.1), (-0.3, -1.0), (0.6, 0.15), (0.1, 0.15), (0.38, 1.0)]
        p = p[:-1]
    elif shape == "moon":
        outer = [(0.95 * math.cos(a), 0.95 * math.sin(a)) for a in [math.pi * (0.3 + 1.4 * k / 60) for k in range(61)]]
        inner = [(0.42 + 0.78 * math.cos(a), 0.22 + 0.78 * math.sin(a)) for a in [math.pi * (1.36 - 0.92 * k / 40) for k in range(41)]]
        inner = [(x, y) for x, y in inner if x * x + y * y < 0.95 ** 2 * 1.02]
        p = outer + inner
    else:  # bell
        p = [(-0.85, -0.7), (0.85, -0.7), (0.62, -0.45)]
        p += [(0.62 - 0.2 * math.sin(math.pi * k / 20) * 0, -0.45 + 1.05 * k / 20) for k in range(1, 20)]
        p += [(0.45 * math.cos(math.pi * k / 16), 0.6 + 0.35 * math.sin(math.pi * k / 16)) for k in range(17)]
        p += [(-0.62, 0.6 - 1.05 * k / 20) for k in range(1, 20)]
        p += [(-0.62, -0.45)]
    return [(x * S, (y + 1.0) * S + 60) for x, y in p]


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


@functools.lru_cache(maxsize=4)
def _sim(key):
    import numpy as np
    from simlab.common.phys2d import World, polyline_caps
    P = json.loads(key)
    rng = np.random.default_rng(P["seed"])
    pts = outline(P["shape"])
    xs = np.array([p[0] for p in pts])
    zs = np.array([p[1] for p in pts])
    w = World(gravity=(0, G * 0.35), e_ball=0.92, mu_ball=0.02, damping=0.0, cap=4000)
    w.bounds = None
    w.set_walls(polyline_caps([(x, -z) for x, z in pts], 5, closed=True), e=0.97, f=0.02)
    w.ev_min = 200
    # start: one ball dropped from the upper middle of the shape
    gx, gz = np.meshgrid(np.linspace(xs.min(), xs.max(), 60), np.linspace(zs.min(), zs.max(), 60))
    ins = _inside(pts, gx.ravel(), gz.ravel())
    cand = np.c_[gx.ravel()[ins], gz.ravel()[ins]]
    # start at the deepest point inside the shape (farthest from every wall)
    dmin = np.full(len(cand), 1e9)
    for (x0, z0) in pts:
        dmin = np.minimum(dmin, np.hypot(cand[:, 0] - x0, cand[:, 1] - z0))
    start = cand[np.argmax(dmin + 0.15 * cand[:, 1])]
    w.add(start[0], -start[1], R, vx=float(rng.uniform(-250, 250)), vy=0.0)
    born = [0.0]
    dt = 1 / 60
    t, track, events = 0.0, [], []
    last_sound = -1.0
    full_t = None
    counts = []
    while t < 50:
        ev = w.step(dt, substeps=8, iters=5)
        n = w.n
        spawned = 0
        if full_t is None:
            for (a, kind, b, sp) in ev:
                if kind != 0 or sp < P["vmin"] or spawned >= 12:
                    continue
                # copy appears just inside the wall, heading back in a fresh direction
                x, y = w.x[a], w.y[a]
                vx, vy = w.vx[a], w.vy[a]
                ang = math.atan2(vy, vx) + rng.uniform(-0.9, 0.9)
                spd = max(math.hypot(vx, vy), P["vmin"] * 1.8)
                nx, ny = x + math.cos(ang) * 2.3 * R, y + math.sin(ang) * 2.3 * R
                d2 = (w.x[:n] - nx) ** 2 + (w.y[:n] - ny) ** 2
                if d2.min() < (2.05 * R) ** 2 or not _inside(pts, np.array([nx]), np.array([-ny]))[0]:
                    continue
                w.add(nx, ny, R, vx=math.cos(ang) * spd, vy=math.sin(ang) * spd)
                born.append(t)
                spawned += 1
                if t - last_sound > 0.025:
                    last_sound = t
                    events.append({"t": t, "kind": "pop", "intensity": min(0.4, 0.12 + sp / 8000),
                                   "pitch": 600.0 + 900.0 * (len(born) % 24) / 24})
            counts.append(w.n)
            # full: no new ball for 2.5 s once the shape is mostly packed
            if len(counts) > 150 and counts[-1] == counts[-150] and counts[-1] > 200:
                full_t = t
                for q in range(6):
                    events.append({"t": t + .1 + q * .12, "kind": "note", "timbre": "bell", "intensity": .55, "pitch": 523.25 * 2 ** (q * 2 / 12)})
        t += dt
        if int(round(t * 60)) % 2 == 0:
            track.append(np.c_[w.x[: w.n], -w.y[: w.n]].astype(np.float32).copy())
        if full_t is not None and t > full_t + 3.5:
            break
    n = w.n
    T = np.zeros((len(track), n, 2), np.float32)
    A = np.zeros((len(track), n), bool)
    for f, p in enumerate(track):
        T[f, : len(p)] = p
        A[f, : len(p)] = True
    return {"track": T, "alive": A, "born": born, "pts": pts, "full_t": full_t, "events": events, "frames": len(track)}


def simulate(P):
    return _sim(json.dumps(P, sort_keys=True))


def plan(P):
    return [{"frames": simulate(P)["frames"], "label": "", "sub": "", "single": True}]


def quality(P):
    s = simulate(P)
    return s["full_t"] is not None and 10 < s["full_t"] < 40 and len(s["born"]) > 250


def facts(P):
    s = simulate(P)
    return {"balls": len(s["born"]), "shape": SHAPES[P["shape"]], "emoji": EMOJI[P["shape"]],
            "seconds": round(s["full_t"] or 0, 1), "topic": "multiplying balls"}


def hud(P, shot, t):
    s = simulate(P)
    f = min(s["frames"] - 1, int(t * FPS))
    n = int(s["alive"][f].sum())
    return [("1 bounce = 2 balls", 200, 76), (f"Can they fill the {SHAPES[P['shape']]}?", 296, 50), (f"{n:,} balls", 1770, 60)]


def build(P, shot, quality):
    import bpy
    import colorsys
    import numpy as np
    from simlab.three_d import anim, bl, kit
    s = simulate(P)
    bl.reset(frames=shot["frames"], samples=24, quality=quality)
    dark = P["bg"] == "#1b1c22"
    bl.studio(P["bg"], light="dramatic" if dark else "soft")
    mm = 0.001
    src = anim.sphere_mesh("mb", R * mm, seg=20)
    bl.assign(src, bl.material("mball", "#ffffff", "glossy", use_object_color=True))
    n = len(s["born"])
    objs = anim.clones(src, n, "mb")
    full_t = s["full_t"] or 1e9
    T = s["track"]
    zmin = float(T[..., 1][s["alive"]].min()) if s["alive"].any() else 0.0
    zmax = float(T[..., 1][s["alive"]].max()) if s["alive"].any() else 1.0

    def base_col(i):
        h = (P["hue0"] + P["spread"] * i / max(1, n - 1)) % 1.0
        r, g, b = colorsys.hsv_to_rgb(h, 0.85, 0.95)
        return (r ** 2.2, g ** 2.2, b ** 2.2, 1.0)

    cols = [base_col(i) for i in range(n)]
    for o, c in zip(objs, cols):
        o.color = c
    track = np.zeros((T.shape[0], T.shape[1], 3), np.float32)
    track[..., 0] = T[..., 0] * mm
    track[..., 2] = T[..., 1] * mm

    def extra(f):
        # after the shape is full, a rainbow wave climbs the mosaic from bottom to top
        t = f / FPS
        if t < full_t + 0.3:
            return
        fi = min(len(T) - 1, int(f))
        u = (t - full_t - 0.3) / 2.2
        for i, o in enumerate(objs):
            z = (T[fi, i, 1] - zmin) / max(1.0, zmax - zmin)
            k = u * 1.4 - z
            if k <= 0:
                o.color = cols[i]
                continue
            h = (P["hue0"] + 0.6 * z + 0.8 * min(k, 1.0)) % 1.0
            r, g, b = colorsys.hsv_to_rgb(h, 0.9, 1.0)
            o.color = (r ** 2.2, g ** 2.2, b ** 2.2, 1.0)

    anim.drive(objs, track, alive=s["alive"], extra=extra)
    # case: glossy rim along the outline + front/back glass panes
    rim = bl.material("rim", "#e9ecf0" if not dark else "#e8b04a", "metal", rough=.2)
    glass = bl.glass_material("case", tint="#f4f8ff", edge="#bcd3ff", density=1.5)
    dep = (2 * R + 6) * mm
    pts = s["pts"] + [s["pts"][0]]
    for k in range(len(pts) - 1):
        (x0, z0), (x1, z1) = pts[k], pts[k + 1]
        L = math.hypot(x1 - x0, z1 - z0)
        if L < 1e-6:
            continue
        o = bl.box("rim", ((L + 9) * mm, dep + 0.008, 10 * mm), ((x0 + x1) / 2 * mm, 0, (z0 + z1) / 2 * mm))
        o.rotation_euler = (0, -math.atan2(z1 - z0, x1 - x0), 0)
        bl.assign(o, rim)
    xs = [p[0] for p in s["pts"]]
    zs = [p[1] for p in s["pts"]]
    for y in (-dep / 2 - 0.004, dep / 2 + 0.004):
        o = bl.box("pane", ((max(xs) - min(xs)) * mm + 0.03, 0.004, (max(zs) - min(zs)) * mm + 0.03),
                   (0, y, (max(zs) + min(zs)) / 2 * mm), bevel=0.003)
        bl.assign(o, glass)
    kit.frame(min(xs) * mm - 0.06, max(xs) * mm + 0.06, 0.0, max(zs) * mm + 0.08, lens=50, side=P["side"] * 0.4, tilt=0.05,
              text_room=0.22)
    anim.no_motion_blur()
    return {"track": [], "events": s["events"]}
