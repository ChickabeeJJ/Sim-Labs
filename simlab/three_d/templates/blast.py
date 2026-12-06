"""Blast strength 0 vs 10,000: a pyramid of blocks next to a force field that fires once."""
NAME = "blast"
STAGE_FRAMES = 96


def sample_params(rng):
    from simlab.three_d import kit
    sets = [[0, 10, 100, 1000, 10000], [0, 50, 500, 5000, 50000], [1, 10, 100, 1000, 10000]]
    return {"levels": sets[int(rng.integers(len(sets)))], "pal": kit.pal_param(rng), "rows": int(rng.integers(5, 9)),
            "shape": str(rng.choice(["pyramid", "wall", "cube"]))}


def plan(P):
    return [{"frames": STAGE_FRAMES, "label": f"{lv:,} power", "sub": "", "level": lv, "i": i} for i, lv in enumerate(P["levels"])]


def facts(P):
    return {"stages": [s["label"] for s in plan(P)], "topic": "blast"}


def build(P, shot, quality):
    import bpy
    from simlab.three_d import bl, kit
    pal = kit.setup(P, shot, quality)
    bl.rb_world(shot["frames"], substeps=20, iterations=12)
    kit.floor_col()
    s = 0.12
    rows = P["rows"]
    proto = bl.box("blk", (s * 0.98, s * 0.98, s * 0.98), (0, 0, -9), bevel=0.005)
    bl.assign(proto, bl.material("blk", "#ffffff", "glossy", use_object_color=True))
    bl.rb_add(proto, "ACTIVE", "BOX", mass=0.2, friction=.6, bounce=.1, margin=0.0005)
    blocks = []
    cols = pal["cols"]
    for r in range(rows):
        if P["shape"] == "pyramid":
            n = rows - r; m = n
        elif P["shape"] == "wall":
            n = rows; m = 1
        else:
            n = m = max(2, rows // 2)
            if r >= n:
                break
        for i in range(n):
            for j in range(m):
                loc = ((i - (n - 1) / 2) * s, (j - (m - 1) / 2) * s, s / 2 + r * s)
                o = proto if not blocks else bl.rb_clone(proto, f"b{len(blocks)}", loc)
                if o is proto:
                    o.location = loc
                o.color = bl.hex_rgba(cols[int(r / max(1, rows - 1) * (len(cols) - 1))])
                blocks.append(o)
    # the charge: a small glowing core whose force field pulses once
    core = kit.sphere(0.05, (0, -0.35, 0.06), "core")
    bl.assign(core, bl.material("core", "#ffb347", "emission"))
    bpy.ops.object.effector_add(type="FORCE", location=(0, -0.35, 0.1))
    fx = bpy.context.active_object
    fld = fx.field
    fld.falloff_type = "SPHERE"
    fld.use_max_distance = True
    fld.distance_max = 2.5
    fld.falloff_power = 2.0
    lv = shot["level"]
    for f, v in ((1, 0.0), (24, 0.0), (25, float(lv) * 0.6), (29, float(lv) * 0.6), (30, 0.0)):
        fld.strength = v
        fld.keyframe_insert("strength", frame=f)
    core.hide_render = False
    core.keyframe_insert("hide_render", frame=24)
    core.hide_render = True
    core.keyframe_insert("hide_render", frame=25)
    kit.cam((1.2, -3.6, 1.4), (0, 0.2, 0.45), lens=40)
    ev = [{"t": 24 / 30, "kind": "thud", "intensity": min(1, 0.2 + lv / 2000), "gain": 1.2},
          {"t": 24 / 30, "kind": "whoosh", "intensity": min(1, 0.2 + lv / 3000)}] if lv > 0 else []
    return {"track": blocks[:80], "sound": "wood", "threshold": 0.9, "max_per_frame": 8, "events": ev}
