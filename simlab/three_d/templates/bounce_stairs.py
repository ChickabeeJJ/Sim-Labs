"""Bounciness 0% to 100%, one level at a time: the same ball drops onto the same landing and
goes down the same staircase into a glass end wall. 0% rolls step by step and stops at the
wall; every level bounces a little more; the last level (100%) never loses any energy, so it
ricochets off the steps and the wall like crazy until the clip ends.

Rewritten 2026-12-19 (owner: "needs more visible change, 0 bounce is roll", then "make it one
by one, and the last one should bounce like crazy"). The old version ran one Bullet ball per
stage that skimmed off a ramp and took nearly the same path at every bounciness. Now the
motion is computed in Python (gravity, restitution e on the normal of every contact, step
corners as round contacts so a rolling ball tips over each edge, an end wall) and replayed in
Blender, so the difference between levels is exact and large.
"""
import functools
import json
import math

NAME = "bounce_stairs"
DIRECT = True
FPS = 30
G = 9.81
R = 0.15                 # ball radius (m)
LAND = 0.6               # landing before the first step
FLOOR_RUN = 0.55         # floor between the last step and the glass end wall
SUB = 16                 # physics substeps per frame
RAINBOW = ["#ff2a3a", "#ff8a00", "#ffd400", "#22d14a", "#1f8bff", "#8a3dff"]


def sample_params(rng):
    from simlab.three_d import kit
    sets = [[0, 25, 50, 75, 100], [0, 20, 40, 60, 80, 100], [0, 50, 90, 99, 100], [0, 30, 60, 90, 100]]
    return {"levels": sets[int(rng.integers(len(sets)))], "pal": kit.pal_param(rng), "steps": int(rng.integers(4, 6)),
            "step_h": float(rng.uniform(0.26, 0.32)), "step_w": float(rng.uniform(0.3, 0.36)),
            "v0": float(rng.uniform(0.6, 0.8)), "drop": float(rng.uniform(0.8, 1.0))}


def _geom(P):
    n, h, w = P["steps"], P["step_h"], P["step_w"]
    return n, h, w, n * h


def _wall_x(P):
    n, h, w, top = _geom(P)
    return n * w + FLOOR_RUN


def _surface(P, x):
    n, h, w, top = _geom(P)
    if x < 0:
        return top
    k = int(x // w)
    return top - (k + 1) * h if k < n else 0.0


def _ground(P, x):
    """Height of the ball centre resting at x, and the contact normal (flat or a step corner)."""
    n, h, w, top = _geom(P)
    best, nrm = _surface(P, x) + R, (0.0, 1.0)
    for k in range(n + 1):
        xe = k * w
        dx = x - xe
        if abs(dx) < R:
            hz = _surface(P, xe - 1e-6)
            z = hz + math.sqrt(R * R - dx * dx)
            if z > best:
                best, nrm = z, (dx / R, (z - hz) / R)
    return best, nrm


def _run(P, e, drop, v0, max_s):
    """One ball: list of (x, z, spin angle) per frame, impacts, frame it came to rest."""
    n, h, w, top = _geom(P)
    wall = _wall_x(P)
    x, z, vx, vz = -LAND * 0.55, top + R + drop, v0, 0.0
    ang, tr, hits, rest_f, still = 0.0, [], [], None, 0
    dt = 1 / (FPS * SUB)
    for f in range(int(max_s * FPS)):
        for _ in range(SUB):
            vz -= G * dt
            x += vx * dt
            z += vz * dt
            gz, (nx, nz) = _ground(P, x)
            if z < gz:
                z = gz
                vn = vx * nx + vz * nz
                if vn < 0:
                    vx -= (1 + e) * vn * nx
                    vz -= (1 + e) * vn * nz
                    if -vn > 0.35:
                        hits.append((f / FPS, -vn, "floor"))
                if abs(vz) < 0.12 and nz > 0.99:          # rolling: no tiny hops, a little resistance
                    vz = 0.0
                    vx *= 1 - 0.08 * dt
            if x + R > wall and vx > 0:                    # glass end wall
                x = wall - R
                if vx > 0.35:
                    hits.append((f / FPS, vx, "wall"))
                vx = -e * vx
            if x - R < -LAND and vx < 0:                   # back edge of the landing
                x = -LAND + R
                vx = -e * vx
            ang += vx * dt / R
        tr.append((x, z, ang))
        still = still + 1 if abs(vx) < 0.03 and abs(vz) < 0.03 else 0
        if rest_f is None and still > 10:
            rest_f = f
    return tr, hits, rest_f


@functools.lru_cache(maxsize=8)
def _sim(key):
    P = json.loads(key)
    out = []
    last = len(P["levels"]) - 1
    for i, lv in enumerate(P["levels"]):
        e = lv / 100.0
        wild = i == last and lv >= 99
        # the last, perfectly bouncy ball is dropped from higher and thrown a bit harder
        drop, v0 = (P["drop"] * 1.5, 2.2) if wild else (P["drop"], P["v0"])
        max_s = 8.0 if wild else 4.5
        tr, hits, rest_f = _run(P, e, drop, v0, max_s)
        # end each stage once the ball has settled (or the time is up)
        frames = len(tr) if rest_f is None else min(len(tr), rest_f + int(0.5 * FPS))
        if not wild:                                   # or once it has rolled up to the end wall
            at_wall = next((f for f, (x, z, a) in enumerate(tr) if x > _wall_x(P) - R - 0.05 and z < R + 0.05), None)
            if at_wall is not None:
                frames = min(frames, at_wall + int(0.7 * FPS))
        frames = max(frames, int(2.5 * FPS))
        out.append({"track": tr[:frames], "hits": [hh for hh in hits if hh[0] * FPS < frames], "frames": frames,
                    "level": lv, "e": e, "wild": wild})
    return out


def simulate(P):
    return _sim(json.dumps(P, sort_keys=True))


def plan(P):
    return [{"frames": s["frames"], "label": f"{s['level']}% bounce", "sub": "", "level": s["level"], "i": i}
            for i, s in enumerate(simulate(P))]


def quality(P):
    return sum(s["frames"] for s in simulate(P)) < 34 * FPS


def facts(P):
    return {"stages": [f"{lv}% bounce" for lv in P["levels"]], "topic": "bounciness"}


def hud(P, shot, t):
    s = simulate(P)[shot["i"]]
    items = [(shot["label"], 250, 88)]
    if s["e"] == 0:
        items.append(("it just rolls", 345, 46))
    elif s["wild"]:
        n = sum(1 for hh in s["hits"] if hh[0] <= t)
        items.append((f"{n} bounces and counting", 345, 46))
    return items


def build(P, shot, quality):
    import numpy as np
    from simlab.three_d import anim, bl, kit
    s = simulate(P)[shot["i"]]
    pal = kit.setup(P, shot, quality, samples=14)
    n, h, w, top = _geom(P)
    depth = 0.9
    # light neutral stairs so every coloured ball stands out
    m = bl.material("st", "#ecebe8", "plastic", rough=0.45) if not pal.get("metal") else bl.textured("st", "concrete")
    o = bl.box("landing", (LAND, depth, top), (-LAND / 2, 0, top / 2), bevel=0.008)
    bl.assign(o, m)
    for k in range(n):
        hk = top - (k + 1) * h
        if hk <= 0.001:
            continue
        o = bl.box(f"step{k}", (w, depth, hk), (k * w + w / 2, 0, hk / 2), bevel=0.008)
        bl.assign(o, m)
    wall = _wall_x(P)
    glass = bl.glass_material("endwall", tint="#f4f8ff", edge="#bcd3ff", density=1.5)
    o = bl.box("endwall", (0.03, depth, top + 0.5), (wall + 0.015, 0, (top + 0.5) / 2), bevel=0.004)
    bl.assign(o, glass)
    L = len(P["levels"])
    col = RAINBOW[round(shot["i"] * (len(RAINBOW) - 1) / max(1, L - 1))]
    ball = kit.sphere(R, (0, 0, top + R), "ball", seg=48)
    bl.assign(ball, bl.material("ball", col, "glossy"))
    F = shot["frames"]
    track = np.zeros((F, 1, 3), np.float32)
    rot = np.zeros((F, 1, 3), np.float32)
    for f in range(F):
        x, z, a = s["track"][min(f, len(s["track"]) - 1)]
        track[f, 0] = (x, 0.0, z)
        rot[f, 0] = (0.0, a, 0.0)
    anim.drive([ball], track, rot=rot)
    anim.no_motion_blur()
    # side view of the whole run: drop height above the landing down to the end wall
    zmax = top + R + P["drop"] * 1.5 + 0.15
    # side view of the whole run (short, steep stairs so it fills the tall 9:16 frame)
    kit.frame(-LAND - 0.1, wall + 0.1, 0.0, zmax, lens=40, side=0.18, tilt=0.06, text_room=0.2)
    events = [{"t": t_, "kind": "glass" if kind == "wall" else ("rubber" if s["e"] > 0.4 else "thud"),
               "intensity": min(1.0, imp / 6), "gain": 0.7} for (t_, imp, kind) in s["hits"]]
    return {"track": [], "events": events}
