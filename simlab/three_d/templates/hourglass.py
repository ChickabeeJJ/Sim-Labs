"""Hourglass necks: the same sand through 2 mm ... 25 mm necks, with the real drain time.

Rewritten 2026-12-19. The old version used Blender particles: the grains tunnelled through the
thin glass shell, so the top bulb emptied in about a second whatever the neck and almost
nothing arrived in the bottom bulb (sand piled on the wooden base outside the glass).

Now the sand is procedural and conserves volume:
* Flow rate follows Beverloo's law for granular flow through an orifice,
  W = C * rho_bulk * sqrt(g) * (D - k*d)^2.5, so it does not depend on how full the bulb is
  (sand, unlike water, drains at a constant rate) and falls off steeply with the neck width D.
* The top surface sinks into a funnel crater at the angle of repose; the bottom pile grows as
  a cone at the same angle until it meets the glass. Both shapes are solved from the volume
  that has passed through the neck, frame by frame.
* A stream of grains falls from the neck to the pile; its width is the neck's width.
Each stage shows the real drain time on a clock; slow necks are sped up (the speed is shown).
"""
import functools
import math

NAME = "hourglass"
DIRECT = True
FPS = 30

# real hourglass (what the clock reports)
SAND_KG = 0.25            # sand in the glass
GRAIN_MM = 0.25           # fine sand
BEVERLOO_C, BEVERLOO_K, RHO_BULK = 0.58, 1.5, 1500.0

# scene geometry (metres; the glass is ~1.5 m tall so the camera numbers stay simple)
H = 0.72                  # half height of the glass (neck to either end)
R = 0.40                  # widest bulb radius
BASE = 0.07               # top of the bottom cap
Z0 = BASE + H             # neck height
REPOSE = math.tan(math.radians(33))
FILL = 0.58               # share of one bulb filled with sand
PRE, HOLD = 12, 22        # still frames before the flow starts / after it ends
SAND = ["#e8c27a", "#ff4f7b", "#2fb6ff", "#4fd16b", "#ffb21f", "#a35bff"]


def sample_params(rng):
    from simlab.three_d import kit
    sets = [[2, 5, 8, 12, 18, 25], [3, 6, 10, 15, 22], [4, 7, 11, 16, 24], [3, 5, 9, 14, 20]]
    return {"necks": sets[int(rng.integers(len(sets)))], "pal": kit.pal_param(rng),
            "sand": str(rng.choice(SAND)), "rainbow": bool(rng.random() < 0.4)}


# ------------------------------------------------------------------ physics (no Blender)
def drain_seconds(neck_mm):
    """Real time for SAND_KG of sand to pass a neck of `neck_mm` (Beverloo)."""
    d = (neck_mm - BEVERLOO_K * GRAIN_MM) / 1000.0
    w = BEVERLOO_C * RHO_BULK * math.sqrt(9.81) * max(d, 1e-5) ** 2.5     # kg/s
    return SAND_KG / w


def fmt_time(s):
    if s < 10:
        return f"{s:.1f} s"
    if s < 60:
        return f"{s:.0f} s"
    m, sec = divmod(int(round(s)), 60)
    return f"{m} min {sec:02d} s" if m < 60 else f"{m // 60} h {m % 60:02d} min"


def clock(s):
    m, sec = divmod(s, 60)
    return f"{int(m)}:{sec:04.1f}" if s < 600 else f"{int(m)}:{int(sec):02d}"


def display_seconds(real_s):
    """On-screen length of the drain: real time up to 2.5 s, then sped up (slower necks still
    take visibly longer, up to 5 s)."""
    if real_s <= 2.5:
        return max(1.0, real_s)
    return min(5.0, 2.5 * (real_s / 2.5) ** 0.3)


def neck_radius(neck_mm):
    """Neck radius in the scene (exaggerated a little so 2 mm is still visible)."""
    return 0.0035 + neck_mm * 0.00105


def radius(a, rn):
    """Glass inner radius at |z| = a*H from the neck (a in 0..1)."""
    a = min(max(a, 0.0), 1.0)
    if a <= 0.6:
        b = math.sin(math.pi / 2 * a / 0.6) ** 0.85
    else:
        b = 1 - 0.22 * ((a - 0.6) / 0.4) ** 2
    return rn + (R - rn) * b


def _grid(rn, n=500):
    import numpy as np
    z = np.linspace(0.0, H, n)
    r = np.array([radius(v / H, rn) for v in z]) * 0.97 - 0.004       # sand sits inside the glass
    return z, np.maximum(r, rn * 0.6)


def _trapz(y, x):
    import numpy as np
    return float(np.sum((y[1:] + y[:-1]) * np.diff(x)) / 2)


def top_volume(L, k, z, r):
    """Sand above the neck (z = height above the neck) under a crater z < L + rho*k."""
    import numpy as np
    lo = np.clip((z - L) / k, 0, r)
    return _trapz(np.pi * (r ** 2 - lo ** 2), z)


def bottom_volume(A, k, z, r):
    """Pile below the neck (z = depth below the neck, floor at H): cone apex A above the floor."""
    import numpy as np
    h = H - z                                     # height above the floor
    hi = np.clip((A - h) / k, 0, r)
    return _trapz(np.pi * hi ** 2, z)


def _solve(fn, target, lo, hi):
    for _ in range(50):
        mid = (lo + hi) / 2
        if fn(mid) < target:
            lo = mid
        else:
            hi = mid
    return (lo + hi) / 2


def top_profile(L, k, z, r, m=40):
    """Closed (rho, z_above_neck) outline of the top sand, 2m points (same count every frame)."""
    import numpy as np
    lo = np.clip((z - L) / k, 0, r)
    ok = lo < r - 1e-6
    if not ok.any():
        return None
    za, zb = z[ok][0], z[ok][-1]
    zs = np.linspace(za, zb, m)
    rr = np.interp(zs, z, r)
    ll = np.clip((zs - L) / k, 0, rr)
    return [(float(a), float(b)) for a, b in zip(rr, zs)] + [(float(a), float(b)) for a, b in zip(ll[::-1], zs[::-1])]


def bottom_profile(A, k, z, r, m=40):
    """Closed outline of the bottom pile in (rho, height above the floor)."""
    import numpy as np
    h = (H - z)[::-1]
    rh = r[::-1]
    hi = np.clip((A - h) / k, 0, rh)
    ok = hi > 1e-6
    if not ok.any():
        return None
    ha, hb = h[ok][0], min(h[ok][-1] + 1e-4, A)
    hs = np.linspace(ha, hb, m)
    hh = np.clip((A - hs) / k, 0, np.interp(hs, h, rh))
    return [(float(a), float(b)) for a, b in zip(hh, hs)] + [(0.0, float(b)) for b in hs[::-1]]


@functools.lru_cache(maxsize=16)
def _stage(neck_mm, i):
    """Frame-by-frame sand shapes, stream grains and sound for one stage."""
    import numpy as np
    rn = neck_radius(neck_mm)
    z, r = _grid(rn)
    v_bulb = top_volume(10.0, 0.05, z, r)
    v0 = FILL * v_bulb
    real = drain_seconds(neck_mm)
    disp = display_seconds(real)
    n_flow = int(round(disp * FPS))
    frames = PRE + n_flow + HOLD
    fall = math.sqrt(2 * (H * 0.9) / 9.81)                  # neck to pile, seconds
    lag = int(round(fall * FPS))
    tops, bots, apex, q_of = [], [], [], []
    for f in range(frames):
        q = min(1.0, max(0.0, (f - PRE) / n_flow))
        qb = min(1.0, max(0.0, (f - PRE - lag) / n_flow))
        q_of.append(q)
        kt = 0.03 + (REPOSE - 0.03) * min(1.0, q / 0.06)       # the crater forms as soon as it flows
        vt = v0 * (1 - q)
        if vt < v0 * 1e-3:
            tops.append(None)
        else:
            L = _solve(lambda x: top_volume(x, kt, z, r), vt, -3.0, H + 2.0)
            tops.append(top_profile(L, kt, z, r))
        vb = v0 * qb
        if vb < v0 * 1e-3:
            bots.append(None)
            apex.append(0.0)
        else:
            A = _solve(lambda x: bottom_volume(x, REPOSE, z, r), vb, 0.0, 3 * H)
            bots.append(bottom_profile(A, REPOSE, z, r))
            apex.append(A)
    # stream grains: emitted at the neck while it flows; the stream is as wide as the neck
    rng = np.random.default_rng(1000 + i)
    rate = int(np.clip(5 + 40 * (rn / 0.03) ** 2, 5, 40))        # grains per frame
    slots, tr = [], []
    dt = 1 / FPS
    for f in range(frames):
        q = q_of[f]
        if 0 < q < 1:
            for _ in range(rate):
                a = rng.uniform(0, 2 * math.pi)
                rr = rn * 0.75 * math.sqrt(rng.random())
                g = {"x": rr * math.cos(a), "y": rr * math.sin(a), "z": Z0 - rng.uniform(0, 0.03),
                     "vz": -rng.uniform(0.1, 0.5), "vx": rng.normal(0, 0.01), "vy": rng.normal(0, 0.01)}
                k_free = next((s for s in range(len(slots)) if slots[s] is None), None)
                if k_free is None:
                    slots.append(None)
                    k_free = len(slots) - 1
                slots[k_free] = g
        pos = []
        for s, g in enumerate(slots):
            if g is None:
                pos.append(None)
                continue
            g["vz"] -= 9.81 * dt
            g["x"] += g["vx"] * dt
            g["y"] += g["vy"] * dt
            g["z"] += g["vz"] * dt
            # pile surface under the grain (cone at the angle of repose, or the floor)
            surf = BASE + max(0.0, apex[f] - math.hypot(g["x"], g["y"]) * REPOSE)
            if g["z"] < surf:
                slots[s] = None
                pos.append(None)
                continue
            pos.append((g["x"], g["y"], g["z"]))
        tr.append(pos)
    n = max(1, len(slots))
    track = np.zeros((frames, n, 3), np.float32)
    alive = np.zeros((frames, n), bool)
    for f, pos in enumerate(tr):
        for s, p in enumerate(pos):
            if p is not None:
                track[f, s] = p
                alive[f, s] = True
    t_flow0, t_flow1 = PRE / FPS, (PRE + n_flow) / FPS
    events = [{"t": t_flow0, "kind": "whoosh", "intensity": 0.15, "gain": 0.4}]
    tt = t_flow0 + fall
    while tt < t_flow1 + fall:
        events.append({"t": tt, "kind": "pour", "intensity": 0.18 + 0.25 * min(1, rn / 0.03), "gain": 0.5})
        tt += 0.12
    events.append({"t": t_flow1 + fall + 0.05, "kind": "note", "timbre": "bell", "intensity": 0.55,
                   "pitch": 523.25 * 2 ** ((i % 5) * 2 / 12)})
    return {"tops": tops, "bots": bots, "track": track, "alive": alive, "frames": frames, "real": real,
            "disp": disp, "n_flow": n_flow, "rn": rn, "events": events}


def plan(P):
    out = []
    for i, n in enumerate(P["necks"]):
        s = _stage(n, i)
        out.append({"frames": s["frames"], "label": f"{n} mm neck", "sub": "", "neck": n, "i": i})
    return out


def quality(P):
    return all(drain_seconds(n) < 3600 for n in P["necks"])


def facts(P):
    times = [fmt_time(drain_seconds(n)) for n in P["necks"]]
    return {"stages": [f"{n} mm neck" for n in P["necks"]], "topic": "hourglass", "necks": P["necks"],
            "times": times, "slowest": times[0], "fastest": times[-1]}


def hud(P, shot, t):
    s = _stage(shot["neck"], shot["i"])
    t_flow = max(0.0, t - PRE / FPS)
    frac = min(1.0, t_flow / (s["n_flow"] / FPS))
    real_t = frac * s["real"]
    speed = s["real"] / s["disp"]
    items = [(shot["label"], 250, 88)]
    if frac >= 1.0:
        items.append((f"Empty in {fmt_time(s['real'])}", 345, 54))
    else:
        items.append((clock(real_t), 345, 60))
        if speed > 1.5 and t_flow > 0:
            items.append((f"{speed:,.0f}x speed", 1760, 44))
    return items


# ------------------------------------------------------------------ Blender
def _revolve(prof, z_of, seg=48):
    """Vertices/faces of a closed (rho, z) outline revolved around the z axis."""
    verts, faces = [], []
    m = len(prof)
    for (rho, zz) in prof:
        for k in range(seg):
            a = 2 * math.pi * k / seg
            verts.append((rho * math.cos(a), rho * math.sin(a), z_of(zz)))
    for i in range(m):
        j = (i + 1) % m
        for k in range(seg):
            k2 = (k + 1) % seg
            faces.append((i * seg + k, i * seg + k2, j * seg + k2, j * seg + k))
    return verts, faces


def _sand_material(name, hexcol):
    from simlab.three_d import bl
    # rough sand catches a lot of light, so it gets the vivid boost and is darkened a bit more
    col = bl.vivid_rgba(bl.hex_rgba(hexcol))
    m = bl.material(name, tuple(c * 0.62 for c in col[:3]) + (1.0,), "plastic", rough=0.85, vivid=False)
    nt = m.node_tree
    bsdf = nt.nodes.get("Principled BSDF")
    noise = nt.nodes.new("ShaderNodeTexNoise")
    bl._inp(noise, "Scale", 900.0)
    bl._inp(noise, "Detail", 2.0)
    bump = nt.nodes.new("ShaderNodeBump")
    bl._inp(bump, "Strength", 0.35)
    bl._inp(bump, "Distance", 0.002)
    nt.links.new(noise.outputs["Fac"], bump.inputs["Height"])
    nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
    return m


def _thin_glass():
    """Thin blown glass: clear where you look straight through, reflective at grazing angles
    (Fresnel). A white semi-transparent veil (the old material) washed the sand colour out."""
    import bpy
    m = bpy.data.materials.new("thin_glass")
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    tr = nt.nodes.new("ShaderNodeBsdfTransparent")
    gl = nt.nodes.new("ShaderNodeBsdfGlossy")
    gl.inputs["Roughness"].default_value = 0.03
    fr = nt.nodes.new("ShaderNodeFresnel")
    fr.inputs["IOR"].default_value = 1.5
    mix = nt.nodes.new("ShaderNodeMixShader")
    nt.links.new(fr.outputs[0], mix.inputs[0])
    nt.links.new(tr.outputs[0], mix.inputs[1])
    nt.links.new(gl.outputs[0], mix.inputs[2])
    nt.links.new(mix.outputs[0], out.inputs["Surface"])
    return m


def build(P, shot, quality):
    import bpy
    from simlab.three_d import anim, bl, kit
    s = _stage(shot["neck"], shot["i"])
    pal = kit.setup(P, shot, quality, samples=14)
    sc = bpy.context.scene
    sc.cycles.transparent_max_bounces = 16      # front + back glass, top and bottom bulb
    sc.cycles.max_bounces = max(sc.cycles.max_bounces, 16)
    rn = s["rn"]
    # glass: both bulbs revolved from one profile, open at the ends where the caps sit
    prof = [(radius(i / 60, rn), -H * i / 60) for i in range(60, -1, -1)]
    prof += [(radius(i / 60, rn), H * i / 60) for i in range(1, 61)]
    verts, faces, seg = [], [], 64
    for (rr, zz) in prof:
        for k in range(seg):
            a = 2 * math.pi * k / seg
            verts.append((rr * math.cos(a), rr * math.sin(a), Z0 + zz))
    for i in range(len(prof) - 1):
        for k in range(seg):
            a0, a1 = i * seg + k, i * seg + (k + 1) % seg
            faces.append((a0, a1, a1 + seg, a0 + seg))
    me = bpy.data.meshes.new("hg")
    me.from_pydata(verts, [], faces)
    g = bpy.data.objects.new("hourglass", me)
    bpy.context.scene.collection.objects.link(g)
    for p in me.polygons:
        p.use_smooth = True
    bl.assign(g, _thin_glass())
    # wooden caps and three posts
    wood = bl.wood_material("cap")
    for zc in (BASE - 0.035, Z0 + H + 0.035):
        bpy.ops.mesh.primitive_cylinder_add(radius=R + 0.12, depth=0.07, location=(0, 0, zc), vertices=96)
        c = bpy.context.active_object
        bl.smooth(c)
        bl.assign(c, wood)
    for k in range(3):
        a = 2 * math.pi * k / 3 + math.pi / 2
        bpy.ops.mesh.primitive_cylinder_add(radius=0.022, depth=2 * H,
                                            location=((R + 0.07) * math.cos(a), (R + 0.07) * math.sin(a), Z0), vertices=24)
        p_ = bpy.context.active_object
        bl.smooth(p_)
        bl.assign(p_, wood)
    # sand colour: one colour, or a new colour per stage
    col = kit.stage_color(pal, shot["i"]) if P.get("rainbow") else P["sand"]
    sm = _sand_material("sand", col)

    def mesh_series(name, profs, z_of):
        out, empty = [], None
        for k, pr in enumerate(profs):
            if pr is None:
                if empty is None:
                    empty = bpy.data.meshes.new(f"{name}_empty")
                out.append(empty)
                continue
            v, f = _revolve(pr, z_of)
            m = bpy.data.meshes.new(f"{name}{k}")
            m.from_pydata(v, [], f)
            m.materials.append(sm)
            out.append(m)
        o = bpy.data.objects.new(name, out[0])
        bpy.context.scene.collection.objects.link(o)
        return o, out

    top, top_m = mesh_series("sand_top", s["tops"], lambda zz: Z0 + zz)
    bot, bot_m = mesh_series("sand_bot", s["bots"], lambda hh: BASE + hh)
    # falling grains
    n = s["track"].shape[1]
    src = anim.sphere_mesh("grain", 0.0055, seg=8)
    bl.assign(src, sm)
    grains = anim.clones(src, n, "g")
    F = s["frames"]

    def swap(f):
        i = int(round(min(F - 1, max(0, f))))
        if top.data is not top_m[i]:
            top.data = top_m[i]
        if bot.data is not bot_m[i]:
            bot.data = bot_m[i]

    anim.drive(grains, s["track"], alive=s["alive"], extra=swap)
    anim.no_motion_blur()
    # a little above the top bulb, so the funnel crater in the sand is visible
    kit.cam((0.0, -3.7, 1.95), (0, 0, Z0 + 0.05), lens=46)
    return {"track": [], "events": s["events"]}
