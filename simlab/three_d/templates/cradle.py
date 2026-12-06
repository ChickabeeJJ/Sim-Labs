"""Newton's cradle: lift 1, 2, 3 ... balls. Ideal elastic chain collisions (momentum and
energy conserved), with a little air damping."""
NAME = "cradle"
DIRECT = True
STAGE_FRAMES = 105


def sample_params(rng):
    from simlab.three_d import kit
    n = int(rng.choice([5, 6, 7]))
    return {"n": n, "lifts": list(range(1, n)), "pal": kit.pal_param(rng), "angle": float(rng.uniform(30, 45)),
            "ball": str(rng.choice(["chrome", "gold", "brushed"])), "L": float(rng.uniform(0.7, 0.9))}


def plan(P):
    return [{"frames": STAGE_FRAMES, "label": f"{k} ball{'s' if k > 1 else ''}", "sub": "", "k": k, "i": i}
            for i, k in enumerate(P["lifts"])]


def facts(P):
    return {"stages": [s["label"] for s in plan(P)], "topic": "newton's cradle"}


def build(P, shot, quality):
    import math
    import bpy
    from simlab.three_d import bl, kit
    pal = kit.setup(P, shot, quality)
    frames = shot["frames"]
    n, k = P["n"], shot["k"]
    r = 0.09
    L = P["L"]
    top = 0.25 + L + r
    fm = bl.textured("fr", "chrome")
    for x in (-(n * r + 0.15), n * r + 0.15):
        for y in (-0.3, 0.3):
            p = bl.box("leg", (0.03, 0.03, top), (x, y, top / 2))
            bl.assign(p, fm)
    for y in (-0.3, 0.3):
        b = bl.box("rail", (2 * (n * r + 0.15) + 0.03, 0.03, 0.03), (0, y, top))
        bl.assign(b, fm)
    base = bl.box("base", (2 * (n * r + 0.3), 0.8, 0.05), (0, 0, 0.025), bevel=0.01)
    bl.assign(base, bl.textured("base", "marble"))
    w = math.sqrt(9.81 / L)
    th0 = math.radians(P["angle"])
    piv = []
    bm = bl.textured("ball", P["ball"])
    wire_m = bl.material("wire", "#d0d0d4", "metal", rough=.3)
    for i in range(n):
        x = (i - (n - 1) / 2) * 2 * r
        bpy.ops.object.empty_add(location=(x, 0, top))
        e = bpy.context.active_object
        ball = kit.sphere(r, (x, 0, top - L), f"b{i}")
        bl.assign(ball, bm)
        ball.parent = e
        ball.location = (0, 0, -L)
        for y in (-0.3, 0.3):
            bpy.ops.mesh.primitive_cylinder_add(radius=0.003, depth=1, vertices=8)
            s = bpy.context.active_object
            bl.assign(s, wire_m)
            ln = math.hypot(L, y)
            s.scale = (1, 1, ln)
            s.parent = e
            s.location = (0, y / 2, -L / 2)
            s.rotation_euler = (-math.atan2(y, L), 0, 0)
        piv.append(e)
    events = []
    t, f = 0.0, 1
    T4 = (math.pi / 2) / w
    side = -1
    amp = th0
    phase = 0
    for f in range(1, frames + 1):
        t = (f - 1) / 30
        c = math.cos(w * t)
        damp = math.exp(-0.12 * t)
        left = -amp * damp * max(c, 0.0)
        right = amp * damp * max(-c, 0.0)
        for i, e in enumerate(piv):
            a = left if i < k else (right if i >= n - k else 0.0)
            e.rotation_euler = (0, -a, 0)
            e.keyframe_insert("rotation_euler", frame=f)
    m = 0
    while True:
        tc = (math.pi / 2 + m * math.pi) / w
        if tc * 30 > frames:
            break
        events.append({"t": tc, "kind": "metal", "intensity": max(0.2, 0.9 * math.exp(-0.12 * tc)), "pitch": 1900.0})
        events.append({"t": tc, "kind": "tick", "intensity": 0.8, "pitch": 3200.0})
        m += 1
    kit.frame(-(n * r + 0.4), n * r + 0.4, 0.0, top + 0.05, lens=45, side=0.12, tilt=0.18)
    return {"track": [], "events": events}
