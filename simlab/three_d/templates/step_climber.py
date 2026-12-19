"""Step climber: a marble lifter of sliding wooden steps. Neighbouring steps move up and down in
turn, so each marble is handed one step higher every half beat, rolls off the top, runs back down
a rail and climbs again - 8 marbles, 7 steps, the last marble GOLD. Recreates the "8 marbles,
seven steps" marble-machine format (satisfyingshortly, 506K views, Dec 2026) with our own
machine. Exact kinematics computed in Python and replayed in Blender."""
import math

NAME = "step_climber"
DIRECT = True
FPS = 30
R = 0.028                 # marble radius (m)


def sample_params(rng):
    from simlab.three_d import kit
    return {"pal": kit.pal_param(rng), "steps": int(rng.choice([6, 7, 8])), "marbles": 8,
            "half": float(rng.uniform(0.5, 0.62)), "hs": float(rng.uniform(0.11, 0.13)), "hue0": float(rng.random()),
            "wood": str(rng.choice(["ash", "walnut", "rosewood"])), "cam_side": float(rng.uniform(0.25, 0.55)),
            "marble": str(rng.choice(["glossy", "glass", "glossy"]))}


W = 0.085                 # step width (x)
DEP = 0.11                # step depth (y)


def _m(phi):
    """Step lift 0..1 with flat dwell at both ends (phi in radians)."""
    p = (phi % (2 * math.pi)) / (2 * math.pi)       # 0..1
    d = 0.14
    if p < d or p > 1 - d:
        return 0.0
    if 0.5 - d <= p <= 0.5 + d:
        return 1.0
    if p < 0.5:
        u = (p - d) / (0.5 - 2 * d)
    else:
        u = 1 - (p - 0.5 - d) / (0.5 - 2 * d)
    return u * u * (3 - 2 * u)


def _return_path(P):
    """Rail from the top of the steps back to the feed: (x, y, z) points."""
    S, hs = P["steps"], P["hs"]
    top = S * hs
    x_end = S * W
    pts = [(x_end - 0.01, 0.0, top + R), (x_end + 0.08, 0.0, top + R - 0.01), (x_end + 0.16, 0.06, top + R - 0.03),
           (x_end + 0.16, 0.16, top + R - 0.06)]
    # long slope back behind the steps
    pts.append((-0.16, 0.16, R + 0.05))
    pts += [(-0.2, 0.1, R + 0.035), (-0.2, 0.0, R + 0.02), (-0.06, 0.0, R + 0.003)]
    return pts


def _poly_len(pts):
    out = [0.0]
    for a, b in zip(pts, pts[1:]):
        out.append(out[-1] + math.dist(a, b))
    return out


def _at(pts, cum, s):
    s = min(max(s, 0.0), cum[-1])
    for k in range(len(pts) - 1):
        if cum[k + 1] >= s:
            u = (s - cum[k]) / max(1e-9, cum[k + 1] - cum[k])
            return tuple(pts[k][q] + (pts[k + 1][q] - pts[k][q]) * u for q in range(3))
    return pts[-1]


def simulate(P, T):
    """Per frame: step lifts and marble positions. Returns (steps (F,S), marbles (F,M,3), events)."""
    S, M, hs, half = P["steps"], P["marbles"], P["hs"], P["half"]
    om = math.pi / half
    F = int(T * FPS)
    rail = _return_path(P)
    cum = _poly_len(rail)
    L = cum[-1]
    v_rail = 0.55
    # marble state: ("rail", s) or ("step", k, since) ; start all queued on the rail
    state = [("rail", L - i * 2.1 * R) for i in range(M)]
    steps = [[0.0] * S for _ in range(F)]
    pos = [[(0.0, 0.0, 0.0)] * M for _ in range(F)]
    events = []
    dt = 1 / FPS
    last_phase = -1
    for f in range(F):
        t = f * dt
        phi = om * t
        lift = [_m(phi + k * math.pi) for k in range(S)]
        steps[f] = lift
        n_half = int(math.floor(phi / math.pi + 0.5))     # index of the dwell we are in/nearest
        in_dwell = abs(phi / math.pi - n_half) < 0.14 * 2
        if in_dwell and n_half != last_phase:
            last_phase = n_half
            # hand-over at this dwell: steps that are up pass their marble one step on
            ups = [k for k in range(S) if lift[k] > 0.99]
            moved = set()
            for k in sorted(ups, reverse=True):
                for j in range(M):
                    st = state[j]
                    if j in moved or st[0] != "step" or st[1] != k:
                        continue
                    if k == S - 1:
                        state[j] = ("rail", 0.0)
                        events.append({"t": t, "kind": "tick", "intensity": 0.35, "pitch": 1500.0})
                    else:
                        state[j] = ("step", k + 1, t)
                        events.append({"t": t + 0.08, "kind": "wood", "intensity": 0.45, "pitch": 420.0 + 45 * k})
                    moved.add(j)
            # step 0 is down: load the first queued marble at the feed
            if lift[0] < 0.01 and not any(s_[0] == "step" and s_[1] == 0 for s_ in state):
                waiting = [j for j in range(M) if state[j][0] == "rail" and state[j][1] >= L - 1e-6 - 0.002]
                if waiting:
                    j = waiting[0]
                    state[j] = ("step", 0, t)
                    events.append({"t": t + 0.08, "kind": "wood", "intensity": 0.4, "pitch": 380.0})
        # rail marbles roll on and queue up at the feed
        on_rail = sorted([j for j in range(M) if state[j][0] == "rail"], key=lambda j: -state[j][1])
        limit = L
        for j in on_rail:
            s = min(state[j][1] + v_rail * dt, limit)
            state[j] = ("rail", s)
            limit = s - 2.1 * R
        for j in range(M):
            st = state[j]
            if st[0] == "rail":
                pos[f][j] = _at(rail, cum, st[1])
            else:
                k, since = st[1], st[2]
                u = min(1.0, (t - since) / 0.16)              # quick roll across onto the new step
                x_from = (k - 1) * W + 0.62 * W if k > 0 else -0.06
                x_to = k * W + 0.62 * W
                x = x_from + (x_to - x_from) * (u * u * (3 - 2 * u))
                z = (k + lift[k]) * hs + R
                pos[f][j] = (x, 0.0, z)
    return steps, pos, events


def timeline(P):
    return P["half"] * 2 * (P["marbles"] + P["steps"] + 4) + 1.0


def plan(P):
    return [{"frames": int(timeline(P) * FPS), "label": "", "sub": "", "single": True}]


def hud(P, shot, t):
    return [(f"{P['marbles']} marbles, {P['steps']} steps", 200, 70), ("Wait for the gold one", 296, 50)]


def facts(P):
    return {"marbles": P["marbles"], "steps": P["steps"], "topic": "marble machine",
            "stages": [f"{P['steps']} steps"]}


def build(P, shot, quality):
    import colorsys
    import bpy
    import numpy as np
    from simlab.three_d import anim, bl, kit
    kit.setup(P, shot, quality, samples=24)
    T = timeline(P)
    steps, pos, events = simulate(P, T)
    F = len(steps)
    S, M, hs = P["steps"], P["marbles"], P["hs"]
    woods = {"ash": ("#e2cfa9", "#b89c70"), "walnut": ("#8a5a3b", "#4e3020"), "rosewood": ("#b5654a", "#7a3a2a")}
    lt, dk = woods[P["wood"]]
    objs = []
    hgts = []
    for k in range(S):
        hgt = (k + 1) * hs + 0.06
        o = bl.box(f"step{k}", (W - 0.004, DEP, hgt), (k * W + W / 2, 0, 0), bevel=0.004)
        bl.assign(o, bl.wood_material(f"sw{k}", lt if k % 2 == 0 else dk, dk if k % 2 == 0 else lt, scale=3.0))
        objs.append(o)
        hgts.append(hgt)
    # frame: back board and side guides so the marbles stay on the steps
    # clear acrylic back plate: the return rail behind stays visible
    back = bl.box("back", (S * W + 0.06, 0.008, S * hs + 0.16), (S * W / 2, DEP / 2 + 0.008, (S * hs + 0.16) / 2 - 0.04), bevel=0.003)
    bl.assign(back, bl.glass_material("backg", tint="#f4f8ff", edge="#cfe0ff", density=1.2))
    for yy in (-DEP / 2 - 0.006,):
        g = bl.box("guide", (S * W + 0.06, 0.006, 0.05), (S * W / 2, yy, 0.0), bevel=0.002)
        bl.assign(g, bl.glass_material("gl", tint="#f4f8ff", edge="#cfe0ff", density=1.5))
    # return rail (two thin chrome rods along the path)
    rail = _return_path(P)
    chrome = bl.textured("rail", "chrome")
    for off in (-0.017, 0.017):
        for a, b in zip(rail, rail[1:]):
            ax, ay, az = a
            bx, by, bz = b
            dx, dy, dz = bx - ax, by - ay, bz - az
            Ln = math.sqrt(dx * dx + dy * dy + dz * dz)
            if Ln < 1e-6:
                continue
            nx, ny = -dy / max(1e-9, math.hypot(dx, dy)), dx / max(1e-9, math.hypot(dx, dy))
            bpy.ops.mesh.primitive_cylinder_add(radius=0.005, depth=Ln + 0.01, vertices=12,
                                                location=((ax + bx) / 2 + nx * off, (ay + by) / 2 + ny * off, (az + bz) / 2 - R * 0.75))
            c = bpy.context.active_object
            c.rotation_euler = (0, math.acos(max(-1, min(1, dz / Ln))), math.atan2(dy, dx))
            bl.assign(c, chrome)
    src = anim.sphere_mesh("mar", R, seg=32)
    mats = []
    for j in range(M):
        if j == M - 1:
            mats.append(bl.textured("mgold", "gold"))
            continue
        r, g, b = colorsys.hsv_to_rgb((P["hue0"] + j / M) % 1.0, 0.85, 0.95)
        hx = "#%02x%02x%02x" % (int(r * 255), int(g * 255), int(b * 255))
        mats.append(bl.glass_material(f"mg{j}", tint=hx, edge="#ffffff", density=12.0) if P["marble"] == "glass"
                    else bl.material(f"mm{j}", hx, "glossy"))
    bl.assign(src, mats[0])
    marbles = anim.clones(src, M, "mar", mats=mats)
    track = np.zeros((F, S + M, 3), np.float32)
    for f in range(F):
        for k in range(S):
            track[f, k] = (k * W + W / 2, 0.0, (k + steps[f][k]) * hs - hgts[k] / 2)
        for j in range(M):
            track[f, S + j] = pos[f][j]
    anim.drive(objs + marbles, track)
    x0, x1 = -0.27, S * W + 0.3
    xc = (x0 + x1) / 2
    zc = S * hs / 2 + 0.02
    hh = math.atan(18 * 9 / 16 / 50)
    d = max((x1 - x0) / 2 / math.tan(hh) * 1.02, (S * hs + 0.2) / 2 / math.tan(math.atan(18 / 50)) / 0.75)
    kit.cam((xc + P["cam_side"] * d * 0.45, -d * 0.88, zc + d * 0.42), (xc, 0.05, zc), lens=50)
    return {"track": [], "events": events}
