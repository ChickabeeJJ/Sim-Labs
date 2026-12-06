"""Pressure 0 vs 10: the same balloon inflated harder each time, until it pops.
(The last stage reaches its limit and bursts.)"""
NAME = "balloon"
STAGE_FRAMES = 96


def sample_params(rng):
    from simlab.three_d import kit
    sets = [[0, 1, 2, 4, 7, 10], [0, 2, 4, 6, 8, 10], [0, 1, 3, 5, 10]]
    return {"levels": sets[int(rng.integers(len(sets)))], "pal": kit.pal_param(rng),
            "shape": str(rng.choice(["sphere", "cube", "capsule", "torus"])), "under": str(rng.choice(["spikes", "none", "plate"]))}


def plan(P):
    return [{"frames": STAGE_FRAMES, "label": f"{lv} pressure", "sub": "", "level": lv, "i": i} for i, lv in enumerate(P["levels"])]


def facts(P):
    return {"stages": [s["label"] for s in plan(P)], "topic": "pressure"}


def build(P, shot, quality):
    import bpy
    from simlab.three_d import bl, kit
    pal = kit.setup(P, shot, quality)
    frames = shot["frames"]
    lv = shot["level"]
    top = max(P["levels"])
    floor = kit.floor_col(collision=True)
    nozzle = bl.box("nozzle", (0.08, 0.08, 0.6), (0, 0, 1.75))
    bl.assign(nozzle, bl.textured("nz", "chrome"))
    o = bl.soft_shape(P["shape"], 0.36, (0, 0, 1.25))
    bl.assign(o, kit.mat_for(pal, shot["i"], "glossy", "bal"))
    vg = o.vertex_groups.new(name="pin")
    vg.add([v.index for v in o.data.vertices if v.co.z > 0.15], 1.0, "REPLACE")
    cl = o.modifiers.new("cloth", "CLOTH")
    s = cl.settings
    s.quality = 12
    s.mass = 0.005
    s.tension_stiffness = 2.5
    s.compression_stiffness = 2.5
    s.bending_stiffness = 0.05
    s.use_pressure = True
    s.vertex_group_mass = "pin"
    s.uniform_pressure_force = 0.0
    s.keyframe_insert("uniform_pressure_force", frame=1)
    s.uniform_pressure_force = 0.0
    s.keyframe_insert("uniform_pressure_force", frame=10)
    s.uniform_pressure_force = 4.0 * lv
    s.keyframe_insert("uniform_pressure_force", frame=70)
    cl.point_cache.frame_end = frames
    sub = o.modifiers.new("sm", "SUBSURF"); sub.levels = 1; sub.render_levels = 1
    ev = [{"t": 0.35, "kind": "whoosh", "intensity": min(1, 0.15 + lv / 12), "gain": 0.6}]
    if lv == top and lv > 0:
        f_b = 72
        bl.burst(o, f_b, (0, 0, 1.0), 0.3, o.active_material, count=500, speed=4.0, shard=True)
        ev += bl.burst_events((f_b - 1) / 30)
    kit.cam((0.2, -3.6, 1.2), (0, 0, 1.05), lens=44)
    return {"track": [o], "sound": "rubber", "deform": True, "threshold": 2.5, "events": ev}
