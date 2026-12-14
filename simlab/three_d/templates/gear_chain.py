"""Gear chain: a big gear turns slowly; it drives a small pinion that shares an axle with the next
big gear, so every stage spins 3x (or 4x) faster. Seven or eight stages later the last gear is
doing tens of thousands of RPM and blurs into a disc. Exact involute-free but correctly meshing
teeth (tooth/gap phase solved per pair), keyframed motion, motion blur. Hook: RPM counter."""
import math

NAME = "gear_chain"
DIRECT = True
FPS = 30
M = 0.0095                      # module (m per tooth)


def sample_params(rng):
    big, pin = [(48, 16), (48, 12), (45, 15), (40, 10)][int(rng.integers(4))]
    return {"big": big, "pin": pin, "stages": int(rng.choice([7, 8])), "rpm0": float(rng.choice([6.0, 8.0, 10.0])),
            "dir": float(rng.choice([-1, 1])), "ang": float(rng.uniform(-62, -42)), "zig": bool(rng.random() < .5),
            "look": str(rng.choice(["brass", "steel", "copper"])), "bg": str(rng.choice(["#1b1c22", "#15161b", "#d9d9de"]))}


def layout(P):
    """Per stage: centre (x, z), depth y, big/pinion angle at t=0, angular speed (rad/s)."""
    Nb, Np = P["big"], P["pin"]
    d = (Nb + Np) * M / 2
    w0 = P["rpm0"] * 2 * math.pi / 60 * P["dir"]
    st = [{"c": (0.0, 0.0), "y": 0.0, "a": 0.0, "w": w0}]
    lift = 0.45 + (P["stages"] - 1) * d * abs(math.sin(math.radians(P["ang"])))
    for k in range(1, P["stages"]):
        ang = math.radians(P["ang"]) if not (P["zig"] and k % 2 == 0) else math.radians(P["ang"] - 40)
        prev = st[-1]
        c = (prev["c"][0] + d * math.cos(ang), prev["c"][1] + d * math.sin(ang))
        phi = ang
        # driver = previous big gear (angle a_i, Nb teeth); driven = this stage's pinion (Np teeth)
        a = phi + math.pi + (Nb / Np) * (phi - prev["a"]) - math.pi / Np
        st.append({"c": c, "y": prev["y"] - 0.034, "a": a, "w": -prev["w"] * Nb / Np})
    for s in st:
        s["c"] = (s["c"][0], s["c"][1] + lift)
    return st


def rpm(P, k):
    return abs(layout(P)[k]["w"]) * 60 / (2 * math.pi)


def timing(P):
    n = P["stages"]
    dwell = [3.0] + [2.2] * (n - 2) + [3.4]
    t, out = 0.6, []
    for k in range(n):
        out.append(t)
        t += dwell[k]
    return out, t + 2.2


def plan(P):
    _, T = timing(P)
    return [{"frames": int(T * FPS), "label": "", "sub": "", "single": True}]


def _fmt(v):
    return f"{v:,.0f}" if v >= 10 else f"{v:.1f}"


def facts(P):
    return {"stages": P["stages"], "ratio": P["big"] // P["pin"], "rpm_first": P["rpm0"], "rpm_last": round(rpm(P, P["stages"] - 1)),
            "topic": "gear chain"}


def hud(P, shot, t):
    ts, T = timing(P)
    k = max(0, sum(1 for x in ts if x <= t + 0.4) - 1)
    ratio = P["big"] // P["pin"] if P["big"] % P["pin"] == 0 else round(P["big"] / P["pin"], 1)
    items = [(f"Each gear spins {ratio}x faster", 210, 70)]
    if t > T - 2.2:
        items.append((f"Last gear: {_fmt(rpm(P, P['stages'] - 1))} RPM", 330, 62))
    else:
        items.append((f"Gear {k + 1}: {_fmt(rpm(P, k))} RPM", 330, 62))
    return items


def _gear_mesh(name, N, thick, bore):
    import bpy
    r = N * M / 2
    ra, rf = r + M, r - 1.25 * M
    p = 2 * math.pi / N
    pts = []
    for j in range(N):
        a = j * p
        for (rr, f) in ((rf, -0.36), (ra, -0.17), (ra, 0.17), (rf, 0.36)):
            pts.append((rr * math.cos(a + f * p), rr * math.sin(a + f * p)))
    n = len(pts)
    verts = [(x, -thick / 2, z) for x, z in pts] + [(x, thick / 2, z) for x, z in pts]
    faces = [tuple(range(n)), tuple(range(n, 2 * n))[::-1]]
    faces += [(i, n + i, n + (i + 1) % n, (i + 1) % n) for i in range(n)]
    me = bpy.data.meshes.new(name)
    me.from_pydata(verts, [], faces)
    me.validate()
    import bmesh
    bm = bmesh.new()
    bm.from_mesh(me)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(me)
    bm.free()
    o = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(o)
    bv = o.modifiers.new("bev", "BEVEL")
    bv.width = 0.0012
    bv.segments = 2
    bv.limit_method = "ANGLE"
    return o


def build(P, shot, quality):
    import bpy
    from simlab.three_d import bl
    bl.reset(frames=shot["frames"], samples=28, quality=quality)
    bpy.context.preferences.edit.keyframe_new_interpolation_type = "LINEAR"
    dark = P["bg"] != "#d9d9de"
    bl.studio(P["bg"], light="dramatic" if dark else "soft")
    st = layout(P)
    n = len(st)
    cols = {"brass": "#c9a14a", "steel": "#b9bec7", "copper": "#c77b4a"}
    m_big = bl.material("big", cols[P["look"]], "metal", rough=0.22)
    m_alt = bl.material("big2", {"brass": "#b9bec7", "steel": "#c9a14a", "copper": "#d7c7a6"}[P["look"]], "metal", rough=0.25)
    m_pin = bl.textured("pin", "chrome")
    m_gold = bl.material("goldg", "#f0b93a", "metal", rough=0.12)
    m_axle = bl.material("axle", "#2a2b30", "metal", rough=0.35)
    T = shot["frames"]
    ts, Tend = timing(P)
    gears = []
    for k, s in enumerate(st):
        cx, cz = s["c"]
        last = k == n - 1
        big = _gear_mesh(f"big{k}", P["big"], 0.026, 0.0)
        bl.assign(big, m_gold if last else (m_big if k % 2 == 0 else m_alt))
        big.location = (cx, s["y"], cz)
        objs = [(big, s["a"])]
        if k > 0:
            pin = _gear_mesh(f"pin{k}", P["pin"], 0.026, 0.0)
            bl.assign(pin, m_gold if last else m_pin)
            pin.location = (cx, s["y"] + 0.034, cz)       # meshes with the previous stage's big gear
            objs.append((pin, s["a"]))
        y0a, y1a = s["y"] - 0.022, 0.06
        bpy.ops.mesh.primitive_cylinder_add(radius=0.014, depth=y1a - y0a, location=(cx, (y0a + y1a) / 2, cz), rotation=(math.pi / 2, 0, 0))
        ax = bpy.context.active_object
        bl.assign(ax, m_axle)
        bpy.ops.mesh.primitive_cylinder_add(radius=P["big"] * M * 0.18, depth=0.03, location=(cx, s["y"] - 0.002, cz), rotation=(math.pi / 2, 0, 0))
        hub = bpy.context.active_object
        bl.assign(hub, m_axle)
        objs.append((hub, s["a"]))
        for (o, a0) in objs:
            # rotation about world y; linear in time (constant speed)
            o.rotation_euler = (0, -a0, 0)
            o.keyframe_insert("rotation_euler", index=1, frame=1)
            o.rotation_euler = (0, -(a0 + s["w"] * (T - 1) / FPS), 0)
            o.keyframe_insert("rotation_euler", index=1, frame=T)
            try:
                for fc in o.animation_data.action.fcurves:
                    for kp in fc.keyframe_points:
                        kp.interpolation = "LINEAR"
            except Exception:
                pass
        gears.append(s)
    # back plate the axles sit in
    xs = [s["c"][0] for s in st]
    zs = [s["c"][1] for s in st]
    R = P["big"] * M / 2 + 0.05
    plate = bl.box("plate", (max(xs) - min(xs) + 2 * R + 0.1, 0.02, max(zs) - min(zs) + 2 * R + 0.1),
                   ((max(xs) + min(xs)) / 2, 0.06, (max(zs) + min(zs)) / 2), bevel=0.01)
    bl.assign(plate, bl.textured("plate", "concrete") if not dark else bl.material("plate", "#2b2c33", "stone"))
    # camera: visit each stage, then pull back to show the whole train
    bpy.context.preferences.edit.keyframe_new_interpolation_type = "BEZIER"
    cam = bl.camera((0, -1.4, 0), (0, 0, 0), lens=50)
    cam.data.dof.use_dof = False
    for k, s in enumerate(st):
        cx, cz = s["c"]
        f0 = max(1, int(ts[k] * FPS))
        f1 = int((ts[k + 1] if k + 1 < n else Tend - 2.2) * FPS) - 8
        for f in (f0, max(f0 + 1, f1)):
            bl.key_cam(cam, f, (cx + 0.08, s["y"] - 1.35, cz + 0.12), (cx, s["y"], cz - 0.02))
    cx, cz = (max(xs) + min(xs)) / 2, (max(zs) + min(zs)) / 2
    span = max(max(xs) - min(xs), (max(zs) - min(zs)) * 9 / 16) + 2 * R
    bl.key_cam(cam, T - 12, (cx, -span * 2.1 - 0.4, cz + 0.15), (cx, 0, cz))
    bl.key_cam(cam, T, (cx, -span * 2.15 - 0.4, cz + 0.15), (cx, 0, cz))
    # audio: clockwork ticks of the gear in view (tooth-pass rate, capped), whirr at the end
    events = []
    for k, s in enumerate(st):
        t0 = ts[k]
        t1 = ts[k + 1] if k + 1 < n else Tend
        rate = abs(s["w"]) / (2 * math.pi) * P["big"]
        step = 1 / min(rate, 18.0)
        t = t0
        while t < t1:
            events.append({"t": t, "kind": "tick", "intensity": min(.55, .25 + .04 * k), "pitch": 1400.0 + 260 * k})
            t += step
        events.append({"t": t0, "kind": "metal", "intensity": .35, "pitch": 500.0 + 90 * k})
        if rate > 60:
            for q in range(int((t1 - t0) / 0.22)):
                events.append({"t": t0 + q * .22, "kind": "whoosh", "intensity": min(.4, .08 * (k - 1))})
    return {"track": [], "events": events}
