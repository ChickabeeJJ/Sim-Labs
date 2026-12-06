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
    sets = [[1, 2, 5, 20, 100], [1, 3, 10, 40, 100], [1, 2, 8, 32, 100]]
    return {"res": sets[int(rng.integers(len(sets)))], "palette": int(rng.integers(len(PALETTES))),
            "target": str(rng.choice(["sphere", "cube", "torus", "cylinder"])), "silky": bool(rng.random() < .5)}


def plan(P):
    return [{"frames": STAGE_FRAMES, "label": f"{r * r:,} vert{'ex' if r == 1 else 'ices'}", "sub": "", "res": r, "i": i}
            for i, r in enumerate(P["res"])]


def facts(P):
    return {"vertices": [r * r for r in P["res"]], "target": P["target"]}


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

    if res == 1:
        # a 1-vertex "cloth" is just a point mass: a tiny bead that drops and bounces off
        bpy.ops.mesh.primitive_uv_sphere_add(radius=0.05, segments=24, ring_count=12, location=(0.05, 0, 1.45))
        bead = bpy.context.active_object
        bl.smooth(bead)
        bl.assign(bead, bl.material("bead", pal["cloth"][0], "glossy"))
        bl.rb_world(frames, substeps=20)
        tgt.modifiers.remove(tgt.modifiers["col"])
        floor.modifiers.remove(floor.modifiers["col"])
        bl.rb_add(tgt, "PASSIVE", "MESH", friction=.5)
        bl.rb_add(floor, "PASSIVE", "BOX", friction=.5)
        bl.rb_add(bead, "ACTIVE", "SPHERE", mass=0.05, friction=.4, bounce=.4)
        bl.camera((0.35, -3.6, 1.6), (0, 0, 0.55), lens=48)
        return {"track": [bead], "sound": "tick", "deform": False, "threshold": 0.6, "events": []}
    bpy.ops.mesh.primitive_grid_add(x_subdivisions=res - 1, y_subdivisions=res - 1, size=1.7, location=(0, 0, 1.45))
    cloth = bpy.context.active_object
    cloth.rotation_euler = (0, 0, 0.3)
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
    s.tension_stiffness = 15 if not P["silky"] else 6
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
