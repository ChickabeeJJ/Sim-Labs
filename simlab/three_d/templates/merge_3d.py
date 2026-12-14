"""Material merge (3D): balls drop into a slim glass case; two equal balls that touch fuse into
the next, bigger, fancier one: rubber -> wood -> clay -> marble -> glass -> chrome -> gold ->
a glowing SUN-like core. The physics is a real 2D ball simulation (C engine) in the plane of the
case, replayed in Blender. Hook: "Can they make the GOLD SUN?"."""
import functools
import json
import math

NAME = "merge_3d"
DIRECT = True
FPS = 30
TIERS = ["rubber", "wood", "clay", "marble", "glass", "chrome", "gold", "core"]
LABELS = ["Rubber", "Wood", "Clay", "Marble", "Glass", "Chrome", "Gold", "THE CORE"]
JX0, JX1, JY0, JY1, WALL = 160, 920, 700, 1700, 26
S = 1 / 1300.0          # px -> m


def sample_params(rng):
    return {"base": float(rng.uniform(34, 37)), "smart": float(rng.uniform(0.68, 0.8)), "seed": int(rng.integers(1 << 30)),
            "bg": str(rng.choice(["#1b1c22", "#202027", "#e8e6e1"])), "rubber": str(rng.choice(["#ff5e78", "#4aa8ff", "#7ee08a"]))}


def radius(P, k):
    return P["base"] * 1.33 ** k


@functools.lru_cache(maxsize=4)
def _sim_cached(key):
    return _simulate(json.loads(key))


def simulate(P):
    return _sim_cached(json.dumps(P, sort_keys=True))


def _simulate(P):
    import numpy as np
    from simlab.common.phys2d import World, polyline_caps
    rng = np.random.default_rng(P["seed"])
    w = World(gravity=(0, 2200), e_ball=0.22, mu_ball=0.35, damping=0.03, cap=256)
    jar = [(JX0 - WALL, JY0 - 60), (JX0 - WALL, JY1 + WALL), (JX1 + WALL, JY1 + WALL), (JX1 + WALL, JY0 - 60)]
    w.set_walls(polyline_caps(jar, WALL), e=0.15, f=0.12)
    w.ev_min = 90
    radii = [radius(P, k) for k in range(len(TIERS))]
    tier = np.zeros(256, int)
    born = np.zeros(256)
    dt = 1 / 60
    t = 0.0
    next_drop = 0.7
    hold = None
    dropper = 540.0
    track, alive, events, merges = [], [], [], []
    best, sun_t, done_t = 0, None, None

    def exposed():
        a = w.alive()
        out = []
        for i in a:
            if not any((j != i and w.y[j] < w.y[i] and abs(w.x[j] - w.x[i]) < (w.r[j] + w.r[i]) * .8) for j in a):
                out.append(i)
        return out

    def new_hold():
        ex = [i for i in exposed() if tier[i] <= 3]
        if ex and rng.random() < P["smart"]:
            i = ex[int(rng.integers(len(ex)))]
            k, x = int(tier[i]), float(w.x[i]) + rng.uniform(-5, 5)
        else:
            k, x = int(rng.choice(4, p=[.3, .3, .25, .15])), rng.uniform(JX0 + 60, JX1 - 60)
        return k, float(np.clip(x, JX0 + radii[k] + 2, JX1 - radii[k] - 2))

    def merge(i, j):
        nonlocal best, sun_t
        k = int(tier[i]) + 1
        mi, mj = 1 / w.im[i], 1 / w.im[j]
        x = (w.x[i] * mi + w.x[j] * mj) / (mi + mj)
        y = (w.y[i] * mi + w.y[j] * mj) / (mi + mj)
        w.remove([i, j])
        r = radii[k]
        n = w.add(float(np.clip(x, JX0 + r, JX1 - r)), float(min(y, JY1 - r)), r, vy=-240.0)[0]
        tier[n], born[n] = k, t
        best = max(best, k)
        merges.append((t, n, k))
        events.append({"t": t, "kind": "pop", "intensity": min(1, .35 + .08 * k)})
        events.append({"t": t + .01, "kind": {4: "glass", 5: "metal", 6: "metal"}.get(k, "wood"), "intensity": .6,
                       "pitch": 300 * 1.19 ** k})
        if k == len(TIERS) - 1:
            sun_t = t
            events.append({"t": t, "kind": "whoosh", "intensity": 1})
            for q in range(6):
                events.append({"t": t + .2 + q * .2, "kind": "note", "timbre": "bell", "intensity": .6, "pitch": 523.25 * 2 ** (q * 2 / 12)})

    hold = new_hold()
    while t < 70:
        if sun_t is None:
            k, tx = hold
            dropper += (tx - dropper) * min(1, dt * 9)
            if t >= next_drop and abs(dropper - tx) < 6:
                i = w.add(dropper, 560.0, radii[k], vy=120.0)[0]
                tier[i], born[i] = k, t
                events.append({"t": t, "kind": "whoosh", "intensity": .12})
                next_drop = t + max(0.24, 0.62 - t * 0.012)
                hold = new_hold()
        ev = w.step(dt, substeps=8, iters=4)
        used = set()
        a = w.alive()
        for p in range(len(a)):
            for q in range(p + 1, len(a)):
                i, j = a[p], a[q]
                if i in used or j in used or tier[i] != tier[j] or tier[i] >= len(TIERS) - 1:
                    continue
                if math.hypot(w.x[i] - w.x[j], w.y[i] - w.y[j]) < w.r[i] + w.r[j] + 1.5:
                    merge(i, j)
                    used.update((i, j))
        for (i, kind, j, sp) in ev[:3]:
            if sp > 220 and kind == 0:
                events.append({"t": t, "kind": "thud", "intensity": min(.45, sp / 1800)})
        t += dt
        if int(round(t * 60)) % 2 == 0:                    # store at 30 fps
            n = w.n
            track.append(np.c_[w.x[:n], w.y[:n], w.ang[:n]].astype(np.float32).copy())
            alive.append(w.active[:n].astype(bool).copy())
        if sun_t is not None and t > sun_t + 2.4:
            break
        hi = [i for i in w.alive() if w.y[i] - w.r[i] < JY0 - 40 and t - born[i] > 1.5]
        if len(hi) > 0 and t > 8:
            done_t = done_t or t
            if t - done_t > 1.5:
                break
        else:
            done_t = None
    n = w.n
    T = np.zeros((len(track), n, 3), np.float32)
    A = np.zeros((len(track), n), bool)
    for f, (p, a) in enumerate(zip(track, alive)):
        T[f, : len(p)] = p
        A[f, : len(a)] = a
    return {"track": T, "alive": A, "tier": tier[:n].copy(), "radii": radii, "events": events, "sun_t": sun_t,
            "merges": merges, "frames": len(track)}


def plan(P):
    s = simulate(P)
    return [{"frames": int(s["frames"]), "label": "", "sub": "", "single": True}]


def facts(P):
    s = simulate(P)
    return {"made_core": s["sun_t"] is not None, "seconds": round(s["sun_t"], 1) if s["sun_t"] else None,
            "merges": len(s["merges"]), "stages": LABELS, "topic": "material merge"}


def quality(P):
    s = simulate(P)
    return s["sun_t"] is not None and 20 < s["sun_t"] < 55


def hud(P, shot, t):
    s = simulate(P)
    best = 0
    for (mt, n, k) in s["merges"]:
        if mt <= t:
            best = max(best, k)
    items = [("Can they make the CORE?", 200, 74)]
    if s["sun_t"] is not None and t >= s["sun_t"]:
        items.append(("THE CORE!", 330, 96))
    else:
        items.append((f"Best: {LABELS[best]}", 320, 52))
    return items


def _core_material():
    """A glowing star-like core: bright emissive yellow-orange with darker convection cells."""
    from simlab.three_d import bl
    m = bl.material("core", "#ffb84d", "emission")
    nt = m.node_tree
    bsdf = nt.nodes.get("Principled BSDF")
    nz = nt.nodes.new("ShaderNodeTexNoise")
    nz.inputs["Scale"].default_value = 18.0
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].color = bl.hex_rgba("#ff6a00")
    ramp.color_ramp.elements[1].color = bl.hex_rgba("#fff1a8")
    nt.links.new(nz.outputs["Fac"], ramp.inputs["Fac"])
    nt.links.new(ramp.outputs["Color"], bsdf.inputs["Emission Color"])
    nt.links.new(ramp.outputs["Color"], bsdf.inputs["Base Color"])
    bsdf.inputs["Emission Strength"].default_value = 6.0
    return m


def _materials(P):
    from simlab.three_d import bl
    ms = [bl.material("rubber", P["rubber"], "rubber"), bl.wood_material("wood", "#d9b48a", "#9c6b43", scale=5.0),
          bl.material("clay", "#d9825b", "ceramic"), bl.textured("marble", "marble", scale=9.0),
          bl.glass_material("glassball", tint="#e8fff6", edge="#5fb894", density=8.0),
          bl.textured("chrome", "chrome"), bl.textured("gold", "gold"), _core_material()]
    return ms


def build(P, shot, quality):
    import numpy as np
    from simlab.three_d import anim, bl, kit
    s = simulate(P)
    bl.reset(frames=shot["frames"], samples=32, quality=quality)
    dark = P["bg"] != "#e8e6e1"
    bl.studio(P["bg"], light="dramatic" if dark else "soft")
    mats = _materials(P)
    tier = s["tier"]
    n = len(tier)
    objs = []
    srcs = {}
    for k in range(len(TIERS)):
        src = anim.sphere_mesh(f"src{k}", s["radii"][k] * S, seg=40 if k >= 3 else 28)
        bl.assign(src, mats[k])
        srcs[k] = src
    import bpy
    for i in range(n):
        o = srcs[int(tier[i])].copy()
        o.name = f"b{i}"
        bpy.context.scene.collection.objects.link(o)
        o.hide_render = False
        objs.append(o)
    for src in srcs.values():
        src.hide_render = True
    T = s["track"]
    track = np.zeros((T.shape[0], n, 3), np.float32)
    track[..., 0] = (T[..., 0] - 540) * S
    track[..., 2] = (JY1 + WALL - T[..., 1]) * S
    rot = np.zeros_like(track)
    rot[..., 1] = T[..., 2]                       # rolling spin from the engine (about the case normal)
    anim.drive(objs, track, alive=s["alive"], rot=rot)
    # slim glass case (front + back panes, side walls, floor)
    dep = s["radii"][-1] * S * 2 + 0.02
    zt = (JY1 + WALL - (JY0 - 60)) * S
    xl, xr = (JX0 - WALL - 540) * S, (JX1 + WALL - 540) * S
    glass = bl.glass_material("case", tint="#f4f8ff", edge="#bcd3ff", density=1.5)
    for y in (-dep / 2 - 0.006, dep / 2 + 0.006):
        o = bl.box("pane", (xr - xl + 0.04, 0.008, zt + 0.02), (0, y, zt / 2), bevel=0.004)
        bl.assign(o, glass)
    for x in (xl - 0.01, xr + 0.01):
        o = bl.box("side", (0.02, dep + 0.03, zt + 0.02), (x, 0, zt / 2), bevel=0.004)
        bl.assign(o, glass)
    base = bl.box("base", (xr - xl + 0.12, dep + 0.12, 0.05), (0, 0, -0.025), bevel=0.01)
    bl.assign(base, bl.textured("plinth", "concrete" if dark else "marble"))
    kit.frame(xl - 0.05, xr + 0.05, -0.05, zt + 0.18, lens=50, tilt=0.06, text_room=0.24)
    anim.no_motion_blur()
    return {"track": [], "events": s["events"]}
