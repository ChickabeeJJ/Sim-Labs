"""Coil posts: a straight row of rainbow posts curls up into a tight spiral, starting at the free
end, each post chiming as it locks into place - 8 posts, then 15, then 30 with a GOLD centre.
Recreates the "Fifteen rainbow posts coil inward" format (satisfyingshortly, 504K views,
Dec 2026) with our own posts. Pure kinematics: the row is a curve whose curvature grows in a
wave from the free end, so every post rides along a smooth path."""
import math

NAME = "coil_posts"
DIRECT = True
FPS = 30
STAGES = [8, 15, 30]
PR = 0.045               # post radius (m)
GAP = 0.105              # distance between post centres along the row (m)


def sample_params(rng):
    from simlab.three_d import kit
    return {"pal": kit.pal_param(rng), "hue0": float(rng.random()), "turn": int(rng.choice([-1, 1])),
            "heights": str(rng.choice(["rising", "wave", "even"])), "cam_side": float(rng.uniform(-0.4, 0.4)),
            "look": str(rng.choice(["glossy", "glossy", "ceramic", "wood"]))}


def _target_curv(n):
    """Curvature per arc length of the final shape: an Archimedean spiral r = r_in + c*theta whose
    turns sit one post-width apart, traced from the outer (fixed) end s=0 to the free centre s=L."""
    L = (n - 1) * GAP
    r_in = 1.6 * PR
    c = (2 * PR + 0.03) / (2 * math.pi)
    # arc length from the inner end as a function of theta (numeric table)
    th, arc, tab = 0.0, 0.0, [(0.0, 0.0)]
    while arc < L:
        r = r_in + c * th
        dth = 0.01
        arc += math.hypot(r, c) * dth
        th += dth
        tab.append((arc, th))

    def k(s):
        a = max(0.0, L - s)                    # distance from the free (inner) end
        lo, hi = 0, len(tab) - 1
        while hi - lo > 1:
            mid = (lo + hi) // 2
            if tab[mid][0] < a:
                lo = mid
            else:
                hi = mid
        r = r_in + c * tab[lo][1]
        return (r * r + 2 * c * c) / (r * r + c * c) ** 1.5
    return k, L


def _shape(n, t_rel, sign):
    """Post centres (n, 2) at progress t_rel in [0, 1]: the coil wave runs from the free end back
    to the fixed end. Returns positions and, per post, how far its own coiling has got (0..1)."""
    k, L = _target_curv(n)
    M = 400
    ss = [L * j / M for j in range(M + 1)]
    W = 0.35 * L + 2 * GAP                      # width of the coiling front
    front = L - t_rel * (L + W)                 # posts with s > front are curling
    xs, ys, ang = [0.0], [0.0], 0.0
    x, y = 0.0, 0.0
    for j in range(M):
        s = (ss[j] + ss[j + 1]) / 2
        f = min(1.0, max(0.0, (s - front) / W))
        f = f * f * (3 - 2 * f)
        ds = ss[j + 1] - ss[j]
        ang += sign * k(s) * f * ds
        x += math.cos(ang) * ds
        y += math.sin(ang) * ds
        xs.append(x)
        ys.append(y)
    pos, prog = [], []
    for i in range(n):
        s = i * GAP
        j = min(M, int(round(s / L * M))) if L > 0 else 0
        pos.append((xs[j], ys[j]))
        f = min(1.0, max(0.0, (s - front) / W))
        prog.append(f)
    return pos, prog


def stage_times(n):
    t_in, coil = 0.8, 2.2 + 0.09 * n
    return t_in, coil, t_in + coil + 1.6


def plan(P):
    out = []
    for i, n in enumerate(STAGES):
        _, _, T = stage_times(n)
        out.append({"frames": int(T * FPS), "label": f"{n} posts", "sub": "Watch them coil", "n": n, "idx": i})
    return out


def facts(P):
    return {"stages": [f"{n} posts" for n in STAGES], "posts": STAGES[-1], "topic": "coiling posts"}


def _heights(P, n):
    out = []
    for i in range(n):
        u = i / max(1, n - 1)
        if P["heights"] == "rising":
            out.append(0.16 + 0.34 * u)
        elif P["heights"] == "wave":
            out.append(0.22 + 0.12 * math.sin(u * math.pi * 3))
        else:
            out.append(0.26)
    return out


def build(P, shot, quality):
    import colorsys
    import bpy
    import numpy as np
    from simlab.three_d import anim, bl, kit
    pal = kit.setup(P, shot, quality, samples=24)
    n = shot["n"]
    F = shot["frames"]
    t_in, coil, T = stage_times(n)
    hs = _heights(P, n)
    last_stage = shot["idx"] == len(STAGES) - 1
    objs = []
    gold = bl.textured("gold", "gold")
    wood_cols = [("#e2cfa9", "#b89c70"), ("#b5654a", "#7a3a2a"), ("#8a5a3b", "#4e3020"), ("#d39b62", "#9c6634")]
    for i in range(n):
        bpy.ops.mesh.primitive_cylinder_add(radius=PR, depth=hs[i], vertices=48, location=(0, 0, hs[i] / 2))
        o = bpy.context.active_object
        o.name = f"post{i}"
        bv = o.modifiers.new("bev", "BEVEL")
        bv.width = 0.008
        bv.segments = 3
        bl.smooth(o)
        if last_stage and i == n - 1:
            m = gold
        elif P["look"] == "wood":
            lt, dk = wood_cols[i % len(wood_cols)]
            m = bl.wood_material(f"pw{i}", lt, dk, scale=3.0)
        else:
            r, g, b = colorsys.hsv_to_rgb((P["hue0"] + i / n * 0.85) % 1.0, 0.85, 0.95)
            m = bl.material(f"pm{i}", "#%02x%02x%02x" % (int(r * 255), int(g * 255), int(b * 255)), P["look"])
        bl.assign(o, m)
        objs.append(o)
    # precompute the motion
    sign = P["turn"]
    track = np.zeros((F, n, 3), np.float32)
    events, locked = [], [False] * n
    final, _ = _shape(n, 1.0, sign)
    cx = sum(p[0] for p in final) / n
    cy = sum(p[1] for p in final) / n
    straight, _ = _shape(n, 0.0, sign)
    for f in range(F):
        t = f / FPS
        tr = min(1.0, max(0.0, (t - t_in) / coil))
        tr = tr * tr * (3 - 2 * tr) if tr < 1 else 1.0
        pos, prog = _shape(n, tr, sign)
        for i, (x, y) in enumerate(pos):
            track[f, i] = (-(y - cy), x - cx, hs[i] / 2)
            if not locked[i] and prog[i] >= 0.999 and f > 0:
                locked[i] = True
                q = sum(locked) - 1
                events.append({"t": t, "kind": "note", "timbre": "mallet", "intensity": 0.45,
                               "pitch": 392.0 * 2 ** ((q * 2) % 24 / 12)})
    events.append({"t": t_in + coil + 0.1, "kind": "note", "timbre": "bell", "intensity": 0.6, "pitch": 784.0})
    anim.drive(objs, track)
    # camera: nearly top-down; it starts on the straight row and eases in on the finished coil
    def fit(xa, ya):
        x0, x1, y0, y1 = float(xa.min()) - 0.12, float(xa.max()) + 0.12, float(ya.min()) - 0.12, float(ya.max()) + 0.12
        lens = 40
        hh, hv = math.atan(18 * 9 / 16 / lens), math.atan(18 / lens)
        d = max((x1 - x0) / 2 / math.tan(hh), (y1 - y0) / 2 / math.tan(hv) / 0.8) * 1.12
        c = ((x0 + x1) / 2, (y0 + y1) / 2 + 0.04 * d, 0.1)
        loc = (c[0] + P["cam_side"] * 0.25 * d, c[1] - 0.42 * d, 0.1 + 0.91 * d)
        return loc, c
    l0, c0 = fit(track[0, :, 0], track[0, :, 1])
    l1, c1 = fit(track[-1, :, 0], track[-1, :, 1])
    cam = kit.cam(l0, c0, lens=40)
    bl.key_cam(cam, 1, l0, c0)
    bl.key_cam(cam, int((t_in + 0.2 * coil) * FPS), l0, c0)
    bl.key_cam(cam, int((t_in + coil) * FPS), l1, c1)
    return {"track": [], "events": events}
