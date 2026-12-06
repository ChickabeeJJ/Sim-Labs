"""Hydraulic press vs objects of increasing softness (or different objects).
A chrome press plate descends onto a concrete anvil and flattens the object."""
NAME = "press"
STAGE_FRAMES = 78
BGS = ["#b8b8bb", "#c9c7c2", "#a9abb0", "#2a2b30"]


def sample_params(rng):
    sets = [[0, 25, 50, 75, 100]]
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
    plate = bl.box("plate", (0.95, 0.95, 0.3), (0, 0, 2.2), bevel=0.01)
    bpy.ops.mesh.primitive_cylinder_add(radius=0.12, depth=3, location=(0, 0, 3.75), vertices=48)
    rod = bpy.context.active_object
    bl.smooth(rod)
    rod.parent = plate
    rod.location = (0, 0, 1.65)
    chrome = bl.textured("chrome", "chrome")
    bl.assign(plate, chrome)
    bl.assign(rod, chrome)
    top = 0.8
    # press depth follows softness: rigid stops it on top, softer ones squash further
    d = 0.44
    half_plate = 0.15
    squash = {True: 0.0}.get(lv <= 0.05, 0.62 * lv)
    low = top + d * (1 - squash) + half_plate + 0.005
    f_dn, f_lo, f_up = 8, 34, 50
    for f, z in ((1, 2.2), (f_dn, 2.2), (f_lo, low), (f_up, low), (76, 2.2)):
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
            bl.collider(c, thickness=0.025, friction=3)
        k = 1.0 - lv
        cl = obj.modifiers.new("cloth", "CLOTH")
        s = cl.settings
        s.quality = 16
        s.mass = 0.03
        s.tension_stiffness = 2 + 60 * k ** 2
        s.compression_stiffness = 2 + 60 * k ** 2
        s.shear_stiffness = 1 + 30 * k ** 2
        s.bending_stiffness = 0.05 + 5 * k ** 2
        s.use_pressure = True
        s.uniform_pressure_force = 2.0 + 8 * k
        cl.collision_settings.distance_min = 0.015
        cl.collision_settings.collision_quality = 4
        cl.point_cache.frame_start = 1
        cl.point_cache.frame_end = frames
        sub = obj.modifiers.new("smooth", "SUBSURF"); sub.levels = 1; sub.render_levels = 1
        sound, deform = "squish", True
    # camera at anvil height so the gap between plate and anvil (the squash) is in view
    bl.camera((0.35, -4.4, top + 0.28), (0, 0, top + 0.45), lens=45)
    ev = [{"t": f_dn / 30, "kind": "whoosh", "intensity": .35}, {"t": f_lo / 30, "kind": "thud", "intensity": .7}]
    if lv >= 0.999:
        # payoff: at 100% the press pops it - the moment the plate has squashed it to half height
        f_b = int(f_dn + (f_lo - f_dn) * ((2.2 - (top + d * 0.5 + half_plate)) / (2.2 - low))) + 1
        bl.burst(obj, f_b, (0, 0, top + d * 0.3), 0.18, obj.active_material, count=900, speed=3.4)
        ev += bl.burst_events((f_b - 1) / 30)
    return {"track": [obj], "sound": sound, "deform": deform, "threshold": 0.9, "events": ev}
