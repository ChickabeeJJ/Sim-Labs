"""Oval notes: marbles hop around an oval of rainbow tiles, one tile per beat, and every tile plays
its own note when a marble lands - one marble, then more join until eight hop together in a round.
Recreates the "Eight marbles circle a rainbow oval, a note per step" format (satisfyingshortly,
266K views, Nov 2026) with our own track. Keyframed hops (parabolas), tiles flash on landing."""
import math

NAME = "oval_notes"
DIRECT = True
FPS = 30


def sample_params(rng):
    from simlab.three_d import kit
    return {"pal": kit.pal_param(rng), "tiles": int(rng.choice([14, 16, 18])), "marbles": 8,
            "hop": float(rng.uniform(0.26, 0.32)), "hue0": float(rng.random()), "a": float(rng.uniform(0.62, 0.72)),
            "b": float(rng.uniform(0.95, 1.1)), "dir": int(rng.choice([-1, 1])), "root": float(rng.choice([196.0, 220.0, 261.63])),
            "marble": str(rng.choice(["chrome", "glass", "glossy"])), "cam_side": float(rng.uniform(-0.3, 0.3)),
            "laps": 3}


def timeline(P):
    """Marble j enters at enter[j] (dropping onto tile 0) and hops until all stop together."""
    h = P["hop"]
    enter = [0.6 + j * 2 * h for j in range(P["marbles"])]
    end = enter[-1] + h * P["tiles"] * 1.0 + 1.0
    end = max(end, 0.6 + P["laps"] * P["tiles"] * h)
    n_hops = int((end - 0.6) / h)
    end = 0.6 + n_hops * h
    return enter, end, end + 2.0


def plan(P):
    enter, end, T = timeline(P)
    return [{"frames": int(T * FPS), "label": "", "sub": "", "single": True}]


def hud(P, shot, t):
    enter, end, T = timeline(P)
    k = sum(1 for e in enter if e <= t + 0.2)
    sub = "1 marble" if k <= 1 else f"{k} marbles"
    return [("A note per step", 200, 76), (sub, 296, 54)]


def facts(P):
    return {"marbles": P["marbles"], "tiles": P["tiles"], "topic": "marble music", "stages": ["1 marble", f"{P['marbles']} marbles"]}


def _tile_xy(P, i):
    ph = P["dir"] * 2 * math.pi * i / P["tiles"] - math.pi / 2
    return P["a"] * math.cos(ph), P["b"] * math.sin(ph)


def build(P, shot, quality):
    import colorsys
    import bpy
    import numpy as np
    from simlab.common.music import scale_freq
    from simlab.three_d import anim, bl, kit
    kit.setup(P, shot, quality, samples=24)
    F = shot["frames"]
    enter, end, T = timeline(P)
    h = P["hop"]
    N = P["tiles"]
    tiles, base_cols = [], []
    tile_m = bl.material("tile", "#ffffff", "ceramic", use_object_color=True)
    for i in range(N):
        x, y = _tile_xy(P, i)
        ang = math.atan2(y / P["b"] ** 2, x / P["a"] ** 2)       # face along the oval's normal
        o = bl.box(f"tile{i}", (0.2, 0.15, 0.06), (x, y, 0.03), bevel=0.012)
        o.rotation_euler = (0, 0, ang)
        bl.assign(o, tile_m)
        r, g, b = colorsys.hsv_to_rgb((P["hue0"] + i / N) % 1.0, 0.85, 0.95)
        c = (r ** 2.2, g ** 2.2, b ** 2.2, 1.0)
        o.color = c
        tiles.append(o)
        base_cols.append(c)
    R = 0.055
    src = anim.sphere_mesh("mar", R, seg=32)
    if P["marble"] == "chrome":
        bl.assign(src, bl.textured("chrome", "chrome"))
    elif P["marble"] == "glass":
        bl.assign(src, bl.glass_material("mglass", tint="#e8f4ff", edge="#9cc8ff", density=6.0))
    else:
        bl.assign(src, bl.material("mgloss", "#f5f5f5", "glossy"))
    M = P["marbles"]
    objs = anim.clones(src, M, "mar")
    track = np.zeros((F, M, 3), np.float32)
    alive = np.zeros((F, M), bool)
    events = []
    hits = [[] for _ in range(N)]
    top = 0.06 + R
    for j in range(M):
        t0 = enter[j]
        for f in range(F):
            t = f / FPS
            if t < t0 - 0.45:
                continue
            alive[f, j] = True
            if t < t0:                               # drop onto tile 0
                u = (t0 - t) / 0.45
                x, y = _tile_xy(P, 0)
                track[f, j] = (x, y, top + 0.9 * u * u)
                continue
            k = min(int((min(t, end) - t0) / h), int((end - t0) / h))
            u = 0.0 if t >= end else ((t - t0) / h - k)
            x0, y0 = _tile_xy(P, k % N)
            x1, y1 = _tile_xy(P, (k + 1) % N)
            hz = 0.11 + 0.02 * (j % 3)
            track[f, j] = (x0 + (x1 - x0) * u, y0 + (y1 - y0) * u, top + 4 * hz * u * (1 - u))
        # landings
        k, t = 0, t0
        while t <= end + 1e-6:
            tile = k % N
            hits[tile].append(t)
            step = tile + (j % 2) * 0          # every tile has its own pitch; marbles share them
            events.append({"t": t, "kind": "note", "timbre": "mallet", "intensity": 0.5 if M < 4 else 0.38,
                           "pitch": scale_freq(step, P["root"], "pentatonic")})
            k += 1
            t = t0 + k * h
    events.append({"t": end + 0.15, "kind": "note", "timbre": "bell", "intensity": 0.7, "pitch": scale_freq(N, P["root"], "pentatonic")})

    def extra(f):
        t = f / FPS
        for i, o in enumerate(tiles):
            g = 0.0
            for th in hits[i]:
                if 0 <= t - th < 0.35:
                    g = max(g, 1 - (t - th) / 0.35)
            if t > end:
                g = max(g, 0.6 * min(1.0, (t - end) / 0.4))
            c = base_cols[i]
            o.color = tuple(min(1.0, c[q] + (1 - c[q]) * 0.55 * g) for q in range(3)) + (1.0,)
            o.location.z = 0.03 - 0.012 * g if t <= end else 0.03

    anim.drive(objs, track, alive=alive, extra=extra)
    a, b = P["a"], P["b"]
    # fit the oval's width (portrait frame) with room for the text above
    d = (a + 0.16) / math.tan(math.atan(18 * 9 / 16 / 40)) * 1.12
    d = max(d, (b + 0.2) * 2.3)
    kit.cam((P["cam_side"] * d * 0.4, -d * 0.5, d * 0.87), (0, 0.12, 0.0), lens=40)
    return {"track": [], "events": events}
