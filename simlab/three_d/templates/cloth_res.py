"""Cloth resolution: the same sheet with 9 vs 100 vs 1,000 vs 10,000 vertices
dropped over an object. Low resolution looks blocky; high looks like silk."""
NAME = "cloth_res"
STAGE_FRAMES = 90

PALETTES = [
    {"bg": "#dadce1", "cloth": ["#ff6b8b", "#ff9f5a", "#5ac8fa", "#8e7dff"], "obj": "#f5f5f7"},
    {"bg": "#18191e", "cloth": ["#e63946", "#f1c453", "#2ec4b6", "#9d4edd"], "obj": "#3a3b44"},
    {"bg": "#f1ece4", "cloth": ["#bc4749", "#6a994e", "#386641", "#f2e8cf"], "obj": "#d6ccc2"},
]


def sample_params(rng):
    # vertices per side; faces = (res - 1)^2  ->  1 face ... 10,000 faces
    sets = [[2, 3, 6, 21, 101], [2, 4, 11, 41, 101], [2, 5, 13, 51, 101]]
    return {"res": sets[int(rng.integers(len(sets)))], "palette": int(rng.integers(len(PALETTES))),
            "target": str(rng.choice(["sphere", "cube", "torus", "cylinder", "cone", "monkey"])), "silky": bool(rng.random() < .5),
            "twist": float(rng.uniform(0, 0.8)), "cloth_size": float(rng.uniform(1.4, 2.0)),
            "drop_h": float(rng.uniform(1.2, 1.7)), "stiff": float(rng.uniform(0.5, 1.6))}


def plan(P):
    return [{"frames": STAGE_FRAMES, "label": f"{(r - 1) ** 2:,} face{'' if r == 2 else 's'}", "sub": "", "res": r, "i": i}
            for i, r in enumerate(P["res"])]


def facts(P):
    return {"faces": [(r - 1) ** 2 for r in P["res"]], "target": P["target"]}


def build(P, shot, quality):
    import bpy
    from simlab.three_d import bl

    pal = PALETTES[P["palette"]]
    frames = shot["frames"]
    res = shot["res"]
    bl.reset(frames=frames, samples=48, quality=quality)
    dark = pal["bg"] < "#5"
    bl.studio(pal["bg"], light="dramatic" if dark else "soft")
    if P["target"] == "sphere":
        bpy.ops.mesh.primitive_uv_sphere_add(radius=0.45, segments=48, ring_count=24, location=(0, 0, 0.45))
    elif P["target"] == "cube":
        bpy.ops.mesh.primitive_cube_add(size=0.75, location=(0, 0, 0.375))
        bpy.context.active_object.modifiers.new("b", "BEVEL").width = 0.03
    elif P["target"] == "torus":
        bpy.ops.mesh.primitive_torus_add(major_radius=0.42, minor_radius=0.16, location=(0, 0, 0.16))
    elif P["target"] == "cone":
        bpy.ops.mesh.primitive_cone_add(radius1=0.45, radius2=0.0, depth=0.9, location=(0, 0, 0.45), vertices=64)
    elif P["target"] == "monkey":
        bpy.ops.mesh.primitive_monkey_add(size=0.8, location=(0, 0, 0.42))
        mk = bpy.context.active_object
        mk.rotation_euler = (-0.35, 0, 0)
        m = mk.modifiers.new("sub", "SUBSURF"); m.levels = 2
        bpy.ops.object.modifier_apply(modifier="sub")
    else:
        bpy.ops.mesh.primitive_cylinder_add(radius=0.38, depth=0.8, location=(0, 0, 0.4), vertices=64)
    tgt = bpy.context.active_object
    bl.smooth(tgt)
    bl.assign(tgt, bl.material("tgt", pal["obj"], "ceramic"))
    tgt.modifiers.new("col", "COLLISION")
    tgt.collision.thickness_outer = 0.012
    tgt.collision.cloth_friction = 5
    floor = bl.box("floor_col", (40, 40, 1), (0, 0, -0.5))
    floor.hide_render = True
    floor.modifiers.new("col", "COLLISION")
    floor.collision.thickness_outer = 0.01

    bpy.ops.mesh.primitive_grid_add(x_subdivisions=res - 1, y_subdivisions=res - 1, size=P.get("cloth_size", 1.7), location=(0, 0, P.get("drop_h", 1.45)))
    cloth = bpy.context.active_object
    cloth.rotation_euler = (0, 0, P.get("twist", 0.3))
    bl.smooth(cloth)
    color = pal["cloth"][shot["i"] % len(pal["cloth"])]
    m = bl.material("cloth", color, "plastic", rough=.5 if not P["silky"] else .3)
    bsdf = m.node_tree.nodes.get("Principled BSDF")
    bl._inp(bsdf, ["Sheen Weight", "Sheen"], 0.8)
    m.use_backface_culling = False
    bl.assign(cloth, m)
    cm = cloth.modifiers.new("cloth", "CLOTH")
    s = cm.settings
    s.quality = 8
    s.mass = 0.3
    s.tension_stiffness = (15 if not P["silky"] else 6) * P.get("stiff", 1.0)
    s.compression_stiffness = 15 if not P["silky"] else 6
    s.shear_stiffness = 5
    s.bending_stiffness = 0.5 if not P["silky"] else 0.05
    s.air_damping = 1.0
    cm.collision_settings.distance_min = 0.008
    cm.collision_settings.use_self_collision = res >= 30
    cm.collision_settings.self_distance_min = 0.006
    cm.point_cache.frame_start = 1
    cm.point_cache.frame_end = frames
    sol = cloth.modifiers.new("thick", "SOLIDIFY")
    sol.thickness = 0.006
    if res >= 20:
        sub = cloth.modifiers.new("sub", "SUBSURF")
        sub.levels = 1
        sub.render_levels = 1
    bl.camera((0.35, -3.6, 1.6), (0, 0, 0.55), lens=48)
    return {"track": [cloth], "sound": "thud", "deform": True, "threshold": 0.8,
            "events": [{"t": 0.05, "kind": "whoosh", "intensity": .35}]}
