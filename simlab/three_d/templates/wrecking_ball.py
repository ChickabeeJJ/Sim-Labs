"""A wrecking ball swings into a wall of 10 vs 2,000 bricks."""
NAME = "wrecking_ball"
STAGE_FRAMES = 110


def sample_params(rng):
    from simlab.three_d import kit
    sets = [[10, 50, 200, 800, 2000], [5, 40, 150, 600, 1800], [10, 100, 300, 900, 2100]]
    return {"counts": sets[int(rng.integers(len(sets)))], "pal": kit.pal_param(rng),
            "ball": str(rng.choice(["chrome", "gold", "brushed"])), "angle": float(rng.uniform(55, 80)),
            "brick": str(rng.choice(["glossy", "plastic", "concrete"]))}


def plan(P):
    return [{"frames": STAGE_FRAMES, "label": f"{n:,} bricks", "sub": "", "count": n, "i": i} for i, n in enumerate(P["counts"])]


def facts(P):
    return {"stages": [s["label"] for s in plan(P)], "topic": "wrecking ball"}


def build(P, shot, quality):
    import math
    import bpy
    from simlab.three_d import bl, kit
    pal = kit.setup(P, shot, quality)
    bl.rb_world(shot["frames"], substeps=16, iterations=12)
    kit.floor_col()
    n = shot["count"]
    # wall at most ~1.9 m wide x 1.9 m tall; extra bricks go into more layers of depth
    cols_n = max(1, min(18, int(round(math.sqrt(n * 1.6)))))
    rows = max(1, min(22, math.ceil(n / cols_n)))
    layers = max(1, math.ceil(n / (cols_n * rows)))
    bw = min(0.22, 1.9 / cols_n)
    bh = min(0.1, 1.9 / rows, bw * 0.5)
    bd = bw * 0.5
    m = bl.textured("brick", "concrete") if P["brick"] == "concrete" else bl.material("brick", "#ffffff", P["brick"], use_object_color=True)
    proto = bl.box("brick", (bw * 0.98, bd * 0.98, bh * 0.98), (0, 0, -9), bevel=0.004)
    bl.assign(proto, m)
    bl.rb_add(proto, "ACTIVE", "BOX", mass=0.5, friction=.7, bounce=.05, margin=0.0005)
    bricks, k = [], 0
    cs = pal["cols"]
    for L in range(layers):
        for r in range(rows):
            for c in range(cols_n):
                if k >= n:
                    break
                off = bw / 2 if r % 2 else 0
                loc = (0.6 + L * bd, (c - (cols_n - 1) / 2) * bw + off, bh / 2 + r * bh)
                o = proto if not bricks else bl.rb_clone(proto, f"br{k}", loc)
                if o is proto:
                    o.location = loc
                o.color = bl.hex_rgba(cs[int(r / max(1, rows - 1) * (len(cs) - 1))])
                bricks.append(o)
                k += 1
    wall_h = rows * bh
    piv = (0.45, 0, max(2.4, wall_h + 1.2))
    Lr = piv[2] - wall_h * 0.5
    a = math.radians(P["angle"])
    bpos = (piv[0] - Lr * math.sin(a), 0, piv[2] - Lr * math.cos(a))
    anchor = bl.box("anchor", (0.05, 0.05, 0.05), piv)
    anchor.hide_render = True
    bl.rb_add(anchor, "PASSIVE", "BOX")
    ball = kit.sphere(0.28, bpos, "wball")
    bl.assign(ball, bl.textured("wb", P["ball"]))
    bl.rb_add(ball, "ACTIVE", "SPHERE", mass=120.0, friction=.4, bounce=.05)
    bpy.ops.object.empty_add(location=piv)
    emp = bpy.context.active_object
    bpy.ops.rigidbody.constraint_add(type="POINT")
    emp.rigid_body_constraint.object1 = anchor
    emp.rigid_body_constraint.object2 = ball
    # visible cable that always spans pivot -> ball (evaluated from the baked ball motion)
    bpy.ops.mesh.primitive_cylinder_add(radius=0.012, depth=1.0, vertices=12, location=(0, 0, 0.5))
    cable = bpy.context.active_object
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    for v in cable.data.vertices:   # lay along +Y from 0..1 (Stretch To works along Y)
        x, y, z = v.co
        v.co = (x, z + 0.5, -y)
    cable.location = piv
    bl.assign(cable, bl.material("cable", "#222226", "metal", rough=.4))
    c = cable.constraints.new("STRETCH_TO")
    c.target = ball
    c.rest_length = 1.0
    c.volume = "NO_VOLUME"
    kit.frame(-1.6, 1.6, 0.0, max(1.6, piv[2]) + 0.1, lens=34, side=-0.1)
    return {"track": [ball] + bricks[:60], "sound": "crack", "threshold": 0.9, "max_per_frame": 8, "events": []}
