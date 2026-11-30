"""Hydraulic press vs objects of increasing softness (or different objects).
A chrome press plate descends onto a concrete anvil and flattens the object."""
NAME = "press"
STAGE_FRAMES = 120
BGS = ["#b8b8bb", "#c9c7c2", "#a9abb0", "#2a2b30"]


def sample_params(rng):
    sets = [[0, 25, 50, 75, 100], [0, 50, 100], [10, 40, 70, 100]]
    return {"levels": sets[int(rng.integers(len(sets)))], "bg": int(rng.integers(len(BGS))),
            "shape": str(rng.choice(["sphere", "capsule", "cube"])),
            "material": str(rng.choice(["gold", "chrome", "jelly", "gold"])),
            "color": str(rng.choice(["#ff5e78", "#59c3ff", "#7ee08a", "#ffb35c", "#b388ff"]))}


def plan(P):
    return [{"frames": STAGE_FRAMES, "label": f"{lv}% Soft", "sub": "vs hydraulic press", "level": lv} for lv in P["levels"]]


def facts(P):
    return {"levels": P["levels"], "shape": P["shape"], "material": P["material"]}


def build(P, shot, quality):
    import bpy
    import bmesh
    from simlab.three_d import bl

    frames = shot["frames"]
    lv = shot["level"] / 100.0
    bl.reset(frames=frames, samples=14, quality=quality)
    dark = BGS[P["bg"]] < "#5"
    bl.studio(BGS[P["bg"]], light="dramatic" if dark else "soft", world_strength=0.5)
    anvil = bl.box("anvil", (1.0, 1.0, 0.8), (0, 0, 0.4), bevel=0.01)
    bl.assign(anvil, bl.textured("concrete", "concrete"))
    # press: piston + plate, keyframed down then up
    plate = bl.box("plate", (0.95, 0.95, 0.12), (0, 0, 2.2), bevel=0.01)
    bpy.ops.mesh.primitive_cylinder_add(radius=0.12, depth=3, location=(0, 0, 3.75), vertices=48)
    rod = bpy.context.active_object
    bl.smooth(rod)
    rod.parent = plate
    rod.location = (0, 0, 1.56)
    chrome = bl.textured("chrome", "chrome")
    bl.assign(plate, chrome)
    bl.assign(rod, chrome)
    top = 0.8
    low = top + 0.13 if lv > 0.05 else top + 0.505  # a rigid object stops the press on top of it
    for f, z in ((1, 2.2), (28, 2.2), (70, low), (88, low), (115, 2.2)):
        plate.location.z = z
        plate.keyframe_insert("location", frame=f)
    obj_z = top + 0.24
    if P["shape"] == "cube":
        bpy.ops.mesh.primitive_cube_add(size=0.42, location=(0, 0, obj_z))
        o = bpy.context.active_object
        m = o.modifiers.new("sub", "SUBSURF"); m.levels = 3; m.subdivision_type = "SIMPLE"
        bpy.ops.object.modifier_apply(modifier="sub")
        c = o.modifiers.new("cast", "CAST"); c.factor = 0.3
        bpy.ops.object.modifier_apply(modifier="cast")
    else:
        bpy.ops.mesh.primitive_uv_sphere_add(radius=0.22, segments=40, ring_count=24, location=(0, 0, obj_z))
        o = bpy.context.active_object
        if P["shape"] == "capsule":
            bm = bmesh.new(); bm.from_mesh(o.data)
            for v in bm.verts:
                v.co.x += 0.12 if v.co.x > 0 else -0.12
            bm.to_mesh(o.data); bm.free()
    obj = o
    bl.smooth(obj)
    mat = bl.material("obj", P["color"], "jelly") if P["material"] == "jelly" else bl.textured("obj", P["material"])
    bl.assign(obj, mat)
    floor = bl.box("floor_col", (40, 40, 1), (0, 0, -0.5))
    floor.hide_render = True
    if lv <= 0.05:
        # rigid: press stops on it (kinematic contact) - object stays intact
        bl.rb_world(frames, substeps=20)
        bl.rb_add(anvil, "PASSIVE", "BOX")
        bl.rb_add(floor, "PASSIVE", "BOX")
        bl.rb_add(obj, "ACTIVE", "CONVEX_HULL", mass=3.0, friction=.6, bounce=.1)
        sound, deform = "metal", False
    else:
        for c in (anvil, plate, floor):
            c.modifiers.new("col", "COLLISION")
            c.collision.thickness_outer = 0.01
            c.collision.cloth_friction = 3
        k = 1.0 - lv
        cl = obj.modifiers.new("cloth", "CLOTH")
        s = cl.settings
        s.quality = 12
        s.mass = 0.5
        s.tension_stiffness = 2 + 60 * k ** 2
        s.compression_stiffness = 2 + 60 * k ** 2
        s.shear_stiffness = 1 + 30 * k ** 2
        s.bending_stiffness = 0.05 + 5 * k ** 2
        s.use_pressure = True
        s.uniform_pressure_force = 1.0 + 12 * k
        cl.collision_settings.distance_min = 0.006
        cl.point_cache.frame_start = 1
        cl.point_cache.frame_end = frames
        sub = obj.modifiers.new("smooth", "SUBSURF"); sub.levels = 1; sub.render_levels = 1
        sound, deform = "squish", True
    bl.camera((0.25, -4.0, 1.6), (0, 0, 1.15), lens=45)
    ev = [{"t": 28 / 30, "kind": "whoosh", "intensity": .4}, {"t": 70 / 30, "kind": "thud", "intensity": .8}]
    return {"track": [obj], "sound": sound, "deform": deform, "threshold": 0.9, "events": ev}
