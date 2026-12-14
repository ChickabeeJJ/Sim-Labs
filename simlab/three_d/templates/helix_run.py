"""Helix run: marbles roll down a chrome double-rail helix and fly into a slim glass box where
they pile up. Waves of 1, 5, 25, then 100 GOLD marbles. On the helix each marble obeys rolling
motion on an incline (5/7 g sin a, small rolling drag); after the exit it is handed to the 2D
ball engine (gravity, contacts, pile) in the plane of the box. Hook: "1... 5... 25... 100"."""
import functools
import json
import math

NAME = "helix_run"
DIRECT = True
FPS = 30
G = 9.81
R_H = 0.30                   # helix radius (m)
R_M = 0.022                  # marble radius
PX = 1000.0                  # engine px per metre


def sample_params(rng):
    return {"turns": float(rng.choice([3.0, 3.5])), "pitch": float(rng.uniform(0.2, 0.24)), "waves": [1, 5, 25, 100],
            "hue0": float(rng.random()), "glass": bool(rng.random() < .5), "dirn": int(rng.choice([1, -1])),
            "bg": str(rng.choice(["#d9d9de", "#efe7dc", "#1b1c22"])), "orbit": float(rng.uniform(.25, .5))}


def _geom(P):
    turns, pitch = P["turns"], P["pitch"]
    phi_end = -math.pi / 2
    phi_0 = phi_end + 2 * math.pi * turns
    c = pitch / (2 * math.pi)                  # dz per radian
    z_end = 0.78
    z0 = z_end + c * (phi_0 - phi_end)
    L = (phi_0 - phi_end) * math.sqrt(R_H ** 2 + c ** 2)
    sin_a = c / math.sqrt(R_H ** 2 + c ** 2)
    return phi_0, phi_end, c, z0, z_end, L, sin_a


def helix_pos(P, s):
    phi_0, phi_end, c, z0, z_end, L, sin_a = _geom(P)
    k = math.sqrt(R_H ** 2 + c ** 2)
    phi = phi_0 - s / k
    return (R_H * math.cos(phi) * P["dirn"], R_H * math.sin(phi), z0 - c * (phi_0 - phi) + R_M + 0.012)


@functools.lru_cache(maxsize=4)
def _sim(key):
    import numpy as np
    from simlab.common.phys2d import World, polyline_caps
    P = json.loads(key)
    phi_0, phi_end, c, z0, z_end, L, sin_a = _geom(P)
    # speed profile along the helix (same for every marble): rolling + quadratic drag
    a0 = 5 / 7 * G * sin_a
    prof_t, prof_s, prof_v = [0.0], [0.0], [0.45]
    dt = 1 / 600
    while prof_s[-1] < L:
        v = prof_v[-1]
        v += (a0 - 0.35 * v * v) * dt
        prof_v.append(v)
        prof_s.append(prof_s[-1] + v * dt)
        prof_t.append(prof_t[-1] + dt)
    T_run = prof_t[-1]
    v_exit = prof_v[-1]
    # release schedule: next marble leaves when the previous is 2.3 radii down the rail
    gap_t = float(np.interp(2.3 * R_M, prof_s, prof_t)) + 0.012
    rel, wave_of, t = [], [], 0.8
    for w, n in enumerate(P["waves"]):
        for q in range(n):
            rel.append(t)
            wave_of.append(w)
            t += gap_t
        t += 1.6 + 0.4 * w
    n = len(rel)
    # box (engine plane y = -R_H), px units, y down; box spans x 80..560 mm, floor at z=0
    sx = -P["dirn"]                      # the helix leaves toward -x*dirn: the box sits on that side
    w_ = World(gravity=(0, G * PX), e_ball=0.25, mu_ball=0.2, damping=0.05, cap=n + 8)
    w_.bounds = None
    zf = 0.0
    box = [(70, -600), (70, 0), (700, 0), (700, -600)]          # (x mm, -z mm): y_px = -z*1000
    w_.set_walls(polyline_caps([(x, y) for x, y in box], 8), e=0.25, f=0.15)
    w_.ev_min = 250
    F_total = int((rel[-1] + T_run + 4.0) * FPS)
    pos = np.zeros((F_total, n, 3), np.float32)
    alive = np.zeros((F_total, n), bool)
    in_box = [False] * n
    idx = {}
    events = []
    steps = 4
    t = 0.0
    land = []
    for f in range(F_total):
        t = f / FPS
        for i in range(n):
            if in_box[i]:
                continue
            tt = t - rel[i]
            if tt < 0:
                continue
            if tt >= T_run:
                # hand over to the engine at the exit (tangent +x * dirn, sloping down)
                ex, ey, ez = helix_pos(P, L)
                vh = v_exit * math.cos(math.asin(sin_a))
                vz = -v_exit * sin_a
                j = w_.add(0.0, -ez * 1000.0, R_M * 1000.0, vx=vh * 1000.0, vy=-vz * 1000.0)[0]
                idx[i] = j
                in_box[i] = True
                continue
            s_ = float(np.interp(tt, prof_t, prof_s))
            pos[f, i] = helix_pos(P, s_)
            alive[f, i] = True
            if abs(tt - 0) < 1 / FPS:
                events.append({"t": t, "kind": "tick", "intensity": .3, "pitch": 2200.0})
        for _ in range(steps):
            ev = w_.step(1 / (FPS * steps), substeps=6, iters=4)
            for (a, kind, b, sp) in ev[:2]:
                if sp > 600:
                    events.append({"t": t, "kind": "glass" if P["glass"] else "tick", "intensity": min(.45, sp / 6000),
                                   "pitch": 1800.0})
        for i, j in idx.items():
            x_m = w_.x[j] / 1000.0
            z_m = -w_.y[j] / 1000.0
            pos[f, i] = (x_m * sx, -R_H, z_m)
            alive[f, i] = True
    # rolling sound along the rail (soft continuous ticks while marbles are on it)
    for k in range(int(F_total / 3)):
        t = k * 3 / FPS
        on = sum(1 for r in rel if r <= t <= r + T_run)
        if on:
            events.append({"t": t, "kind": "tick", "intensity": min(.18, .03 + .01 * on), "pitch": 900.0 + 40 * (k % 5)})
    return {"pos": pos, "alive": alive, "rel": rel, "wave": wave_of, "T_run": T_run, "frames": F_total, "events": events,
            "box": box}


def simulate(P):
    return _sim(json.dumps(P, sort_keys=True))


def plan(P):
    return [{"frames": simulate(P)["frames"], "label": "", "sub": "", "single": True}]


def quality(P):
    s = simulate(P)
    z = s["pos"][-1, :, 2]
    return 15 < s["frames"] / FPS < 48 and float(z.min()) > -0.05 and float(z.max()) < 0.58


def facts(P):
    return {"marbles": sum(P["waves"]), "waves": P["waves"], "topic": "helix marble run"}


def hud(P, shot, t):
    s = simulate(P)
    done = sum(1 for r in s["rel"] if r + s["T_run"] + 0.3 <= t)
    wv = max([w for r, w in zip(s["rel"], s["wave"]) if r <= t] or [0])
    seq = "  ".join(str(n) for n in P["waves"][: wv + 1])
    return [("1, 5, 25, then 100 GOLD", 200, 66), (seq, 300, 56), (f"{done} in the box", 1760, 52)]


def build(P, shot, quality):
    import bpy
    import colorsys
    from simlab.three_d import anim, bl
    s = simulate(P)
    bl.reset(frames=shot["frames"], samples=28, quality=quality)
    dark = P["bg"] == "#1b1c22"
    bl.studio(P["bg"], light="dramatic" if dark else "soft")
    phi_0, phi_end, c, z0, z_end, L, sin_a = _geom(P)
    rail = bl.textured("rail", "chrome")
    k = math.sqrt(R_H ** 2 + c ** 2)
    for off in (-0.017, 0.017):
        cu = bpy.data.curves.new("rail", "CURVE")
        cu.dimensions = "3D"
        cu.bevel_depth = 0.0045
        cu.bevel_resolution = 4
        sp = cu.splines.new("POLY")
        N = 900
        sp.points.add(N - 1)
        for q in range(N):
            ss = L * q / (N - 1)
            phi = phi_0 - ss / k
            rr = R_H + off
            sp.points[q].co = (rr * math.cos(phi) * P["dirn"], rr * math.sin(phi), z0 - c * (phi_0 - phi) + 0.006, 1)
        o = bpy.data.objects.new("rail", cu)
        bpy.context.scene.collection.objects.link(o)
        o.data.materials.append(rail)
    pole_m = bl.wood_material("pole", "#d9b48a", "#9c6b43", scale=4.0)
    bpy.ops.mesh.primitive_cylinder_add(radius=0.05, depth=z0 + 0.15, location=(0, 0, (z0 + 0.15) / 2))
    bl.assign(bpy.context.active_object, pole_m)
    for q in range(int(P["turns"] * 4)):            # spokes holding the rails
        phi = phi_0 - q * (math.pi / 2)
        z = z0 - c * (phi_0 - phi) - 0.01
        bpy.ops.mesh.primitive_cylinder_add(radius=0.006, depth=R_H, location=(R_H / 2 * math.cos(phi) * P["dirn"], R_H / 2 * math.sin(phi), z),
                                            rotation=(0, math.pi / 2, math.atan2(math.sin(phi), math.cos(phi) * P["dirn"])))
        bl.assign(bpy.context.active_object, rail)
    # slim glass box in the plane y = -R_H
    gl = bl.glass_material("box", tint="#f4f8ff", edge="#bcd3ff", density=1.5)
    x0, x1 = -0.07 * P["dirn"], -0.70 * P["dirn"]
    xl, xr = min(x0, x1), max(x0, x1)
    dep = 2 * R_M + 0.012
    for y in (-R_H - dep / 2 - 0.005, -R_H + dep / 2 + 0.005):
        o = bl.box("pane", (xr - xl + 0.03, 0.006, 0.62), ((xl + xr) / 2, y, 0.31), bevel=0.003)
        bl.assign(o, gl)
    for x in (xl - 0.004, xr + 0.004):
        o = bl.box("side", (0.012, dep + 0.02, 0.62), (x, -R_H, 0.31), bevel=0.003)
        bl.assign(o, gl)
    # marbles: wave colours, last wave gold
    n = len(s["rel"])
    srcs = []
    for w in range(len(P["waves"])):
        src = anim.sphere_mesh(f"m{w}", R_M, seg=32)
        if w == len(P["waves"]) - 1:
            bl.assign(src, bl.textured(f"mw{w}", "gold"))
        else:
            r, g, b = colorsys.hsv_to_rgb((P["hue0"] + w * 0.27) % 1, .7, .95)
            mat = (bl.glass_material(f"mw{w}", tint="#%02x%02x%02x" % (int(r * 255), int(g * 255), int(b * 255)), edge="#ffffff", density=12.0)
                   if P["glass"] else bl.material(f"mw{w}", (r, g, b, 1), "glossy"))
            bl.assign(src, mat)
        srcs.append(src)
    objs = []
    for i in range(n):
        o = srcs[s["wave"][i]].copy()
        o.name = f"mb{i}"
        bpy.context.scene.collection.objects.link(o)
        objs.append(o)
    for src in srcs:
        src.hide_render = True
    anim.drive(objs, s["pos"], alive=s["alive"])
    # camera: slow orbit framing helix + box
    F = shot["frames"]
    cam = bl.camera((0, -3, 1), (0, 0, 0.5), lens=40)
    zc = (z0 + 0.0) / 2
    for f, a in ((1, -P["orbit"]), (F, P["orbit"])):
        d = 2.9
        bl.key_cam(cam, f, (-0.18 * P["dirn"] + d * math.sin(a), -d * math.cos(a), zc + 0.75), (-0.15 * P["dirn"], -0.1, zc - 0.05))
    anim.no_motion_blur()
    return {"track": [], "events": s["events"]}
