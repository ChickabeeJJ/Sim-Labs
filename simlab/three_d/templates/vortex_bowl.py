"""Vortex strength 0 vs 100: marbles in a bowl under a swirling force field."""
NAME = "vortex_bowl"
STAGE_FRAMES = 110


def sample_params(rng):
    from simlab.three_d import kit
    sets = [[0, 5, 20, 50, 100], [0, 10, 25, 60, 120], [0, 2, 10, 40, 80]]
    return {"levels": sets[int(rng.integers(len(sets)))], "pal": kit.pal_param(rng), "n": int(rng.choice([150, 250, 400])),
            "material": str(rng.choice(["glossy", "metal", "ceramic"]))}


def plan(P):
    return [{"frames": STAGE_FRAMES, "label": f"Vortex {lv}", "sub": "", "level": lv, "i": i} for i, lv in enumerate(P["levels"])]


def facts(P):
    return {"stages": [s["label"] for s in plan(P)], "topic": "vortex"}


def build(P, shot, quality):
    import bpy
    from simlab.three_d import bl, kit
    pal = kit.setup(P, shot, quality)
    bl.rb_world(shot["frames"], substeps=20, iterations=10)
    kit.floor_col()
    b = kit.bowl(0.9)
    gm = bl.material("bowl", "#f4f8ff", "glossy", rough=0.03)
    bl._inp(gm.node_tree.nodes.get("Principled BSDF"), "Alpha", 0.18)
    bl.assign(b, gm)
    bl.rb_add(b, "PASSIVE", "MESH", friction=.2)
    r = 0.045
    proto = kit.sphere(r, (0, 0, -9), "m", seg=16)
    bl.assign(proto, bl.material("m", "#ffffff", P["material"], use_object_color=True))
    bl.rb_add(proto, "ACTIVE", "SPHERE", mass=0.05, friction=.2, bounce=.3, margin=0.0005)
    balls, n, cols = [], P["n"], pal["cols"]
    side = 9
    for k in range(n):
        layer, idx = divmod(k, side * side)
        i, j = divmod(idx, side)
        loc = ((i - 4) * 0.1 + (layer % 2) * 0.03, (j - 4) * 0.1, 0.4 + layer * 0.1)
        o = proto if not balls else bl.rb_clone(proto, f"m{k}", loc)
        if o is proto:
            o.location = loc
        ang = (i - 4, j - 4)
        import math
        f = (math.atan2(ang[1], ang[0]) / (2 * math.pi) + 0.5) * (len(cols) - 1)
        o.color = bl.hex_rgba(cols[int(f)])
        balls.append(o)
    bpy.ops.object.effector_add(type="VORTEX", location=(0, 0, 0))
    fx = bpy.context.active_object
    lv = shot["level"]
    fx.field.strength = 0.0
    fx.field.keyframe_insert("strength", frame=1)
    fx.field.keyframe_insert("strength", frame=30)
    fx.field.strength = float(lv) * 3.0
    fx.field.keyframe_insert("strength", frame=45)
    kit.cam((0.0, -2.9, 2.6), (0, 0, 0.35), lens=40)
    return {"track": balls[:80], "sound": "glass", "threshold": 0.7, "max_per_frame": 6, "events": [], "impact_gain": 0.4}
