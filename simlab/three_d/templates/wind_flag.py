"""A flag in 0 vs 200 km/h wind (cloth + wind force field)."""
NAME = "wind_flag"
STAGE_FRAMES = 100


def sample_params(rng):
    from simlab.three_d import kit
    sets = [[0, 10, 30, 60, 120, 200], [0, 20, 50, 100, 200], [0, 5, 25, 80, 160]]
    return {"speeds": sets[int(rng.integers(len(sets)))], "pal": kit.pal_param(rng), "res": int(rng.choice([40, 60])),
            "shape": str(rng.choice(["flag", "banner", "square"]))}


def plan(P):
    return [{"frames": STAGE_FRAMES, "label": f"{s} km/h", "sub": "", "speed": s, "i": i} for i, s in enumerate(P["speeds"])]


def facts(P):
    return {"stages": [s["label"] for s in plan(P)], "topic": "wind"}


def build(P, shot, quality):
    import bpy
    from simlab.three_d import bl, kit
    pal = kit.setup(P, shot, quality)
    w, h = {"flag": (1.2, 0.8), "banner": (1.5, 0.55), "square": (1.0, 1.0)}[P["shape"]]
    bpy.ops.mesh.primitive_cylinder_add(radius=0.025, depth=2.6, vertices=24, location=(-w / 2, 0, 1.3))
    pole = bpy.context.active_object
    bl.assign(pole, bl.textured("pole", "chrome"))
    res = P["res"]
    bpy.ops.mesh.primitive_grid_add(x_subdivisions=res, y_subdivisions=int(res * h / w), size=1, location=(0, 0, 2.6 - h / 2))
    fl = bpy.context.active_object
    fl.scale = (w, h, 1)
    fl.rotation_euler = (1.5708, 0, 0)
    bpy.ops.object.transform_apply(rotation=True, scale=True)
    vg = fl.vertex_groups.new(name="pin")
    vg.add([v.index for v in fl.data.vertices if v.co.x < -w / 2 + 1e-3], 1.0, "REPLACE")
    bl.smooth(fl)
    m = kit.mat_for(pal, shot["i"], "plastic", "flag")
    m.use_backface_culling = False
    bl._inp(m.node_tree.nodes.get("Principled BSDF"), ["Sheen Weight", "Sheen"], 0.6)
    bl.assign(fl, m)
    cl = fl.modifiers.new("cloth", "CLOTH")
    s = cl.settings
    s.quality = 8
    s.mass = 0.006
    s.air_damping = 1.0
    s.tension_stiffness = 25
    s.bending_stiffness = 0.2
    s.vertex_group_mass = "pin"
    cl.point_cache.frame_end = shot["frames"]
    sol = fl.modifiers.new("t", "SOLIDIFY"); sol.thickness = 0.004
    sp = shot["speed"]
    if sp > 0:
        bpy.ops.object.effector_add(type="WIND", location=(-w - 0.5, 0, 2.2))
        fx = bpy.context.active_object
        fx.rotation_euler = (0, 1.5708, 0)
        fx.field.strength = sp * 0.35
        fx.field.noise = min(2.0, sp / 60)
        fx.field.flow = 0.5
    kit.cam((0.3, -4.4, 1.8), (0.1, 0, 1.9), lens=40)
    return {"track": [], "events": [{"t": 0.2, "kind": "whoosh", "intensity": min(1, 0.1 + sp / 200), "gain": 0.8}] if sp > 0 else []}
