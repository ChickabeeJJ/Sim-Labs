"""1 pin vs 100 pins: a heavy ball rolls off a ramp into a triangle of pins."""
NAME = "bowling"
STAGE_FRAMES = 105


def sample_params(rng):
    from simlab.three_d import kit
    sets = [[1, 3, 10, 36, 105], [1, 6, 15, 45, 105], [1, 3, 10, 21, 55, 105]]
    return {"counts": sets[int(rng.integers(len(sets)))], "pal": kit.pal_param(rng),
            "ball": str(rng.choice(["chrome", "gold", "glossy"])), "pin_h": float(rng.uniform(0.38, 0.5))}


def plan(P):
    return [{"frames": STAGE_FRAMES, "label": f"{n:,} pin{'s' if n > 1 else ''}", "sub": "", "count": n, "i": i}
            for i, n in enumerate(P["counts"])]


def facts(P):
    return {"stages": [s["label"] for s in plan(P)], "topic": "bowling"}


def build(P, shot, quality):
    import math
    import bpy
    from simlab.three_d import bl, kit
    pal = kit.setup(P, shot, quality, size=80, back_y=16)
    for nm in ("fill", "rim"):                 # these panels sit inside this wide camera's view
        o = bpy.data.objects.get(nm)
        if o is not None:
            bpy.data.objects.remove(o, do_unlink=True)
    bl.rb_world(shot["frames"], substeps=24, iterations=20)
    kit.floor_col(friction=0.4)
    n = shot["count"]
    rows = 1
    while rows * (rows + 1) // 2 < n:
        rows += 1
    h = P["pin_h"]
    r = h * 0.17
    sp = r * 3.0
    bpy.ops.mesh.primitive_cylinder_add(radius=r, depth=h, vertices=24, location=(0, 0, -9))
    proto = bpy.context.active_object
    sub = proto.modifiers.new("b", "BEVEL"); sub.width = r * 0.5; sub.segments = 3
    bl.smooth(proto)
    bl.assign(proto, bl.material("pin", "#ffffff", "ceramic", use_object_color=True))
    bl.rb_add(proto, "ACTIVE", "CYLINDER", mass=0.4, friction=.4, bounce=.3)
    pins, k = [], 0
    x0 = 0.6
    for row in range(rows):
        for j in range(row + 1):
            if k >= n:
                break
            loc = (x0 + row * sp * 0.866, (j - row / 2) * sp, h / 2 + 0.001)
            o = proto if not pins else bl.rb_clone(proto, f"pin{k}", loc)
            if o is proto:
                o.location = loc
            f = row / max(1, rows - 1) * (len(pal["cols"]) - 1)
            ca, cb = bl.hex_rgba(pal["cols"][int(f)]), bl.hex_rgba(pal["cols"][min(int(f) + 1, len(pal["cols"]) - 1)])
            t = f - int(f)
            o.color = tuple(ca[q] * (1 - t) + cb[q] * t for q in range(3)) + (1,)
            pins.append(o)
            k += 1
    rp, (xt, zt), _ = kit.ramp(width=0.7, height=1.1, length=1.3, x0=-0.6)
    bl.assign(rp, kit.mat_for(pal, 5, "plastic", "rp"))
    bl.rb_add(rp, "PASSIVE", "MESH", friction=.3)
    br = 0.16
    ball = kit.sphere(br, kit.on_ramp((xt, zt), -0.6, 1.1, br))
    bl.assign(ball, bl.textured("ball", P["ball"]) if P["ball"] != "glossy" else kit.mat_for(pal, shot["i"], "glossy", "ball"))
    bl.rb_add(ball, "ACTIVE", "SPHERE", mass=7.0, friction=.3, bounce=.1)
    depth = x0 + rows * sp
    kit.cam((-2.6, -2.2, 1.9), ((depth - 1.2) / 2, 0, 0.2), lens=30 if depth < 1.6 else 26)
    return {"track": [ball] + pins[:80], "sound": "wood", "threshold": 0.8, "max_per_frame": 8, "events": []}
