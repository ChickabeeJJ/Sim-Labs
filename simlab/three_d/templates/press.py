"""Hydraulic press vs objects of increasing softness (or different objects).
A chrome press plate descends onto a concrete anvil and flattens the object."""
NAME = "press"
STAGE_FRAMES = 78
BGS = ["#b8b8bb", "#c9c7c2", "#a9abb0", "#2a2b30"]


def sample_params(rng):
    sets = [[0, 25, 50, 75, 100]]
    return {"levels": sets[int(rng.integers(len(sets)))], "bg": int(rng.integers(len(BGS))),
            "shape": str(rng.choice(["sphere", "capsule", "cube", "torus", "cylinder"])),
            "material": str(rng.choice(["gold", "chrome", "jelly", "gold"])),
            "color": str(rng.choice(["#ff5e78", "#59c3ff", "#7ee08a", "#ffb35c", "#b388ff"])),
            "size": float(rng.uniform(0.34, 0.5)), "press_frames": int(rng.integers(20, 40)),
            "anvil": str(rng.choice(["concrete", "marble", "chrome"])), "round_plate": bool(rng.random() < .4)}


def plan(P):
    return [{"frames": STAGE_FRAMES + (30 if lv == 0 else 0), "label": f"{lv}% Soft", "sub": "vs hydraulic press", "level": lv} for lv in P["levels"]]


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
    bl.assign(anvil, bl.textured("anvil", P.get("anvil", "concrete")))
    # press: piston + plate, keyframed down then up
    if P.get("round_plate"):
        bpy.ops.mesh.primitive_cylinder_add(radius=0.5, depth=0.3, location=(0, 0, 2.2), vertices=64)
        plate = bpy.context.active_object
        bl.smooth(plate)
    else:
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
    d = P.get("size", 0.44)
    half_plate = 0.15
    # the press always comes down hard; softer objects squash flatter (100% -> a pancake),
    # the rigid 0% one can't give way and shatters
    squash = 0.97 if lv <= 0.05 else 0.45 + 0.45 * lv
    low = top + d * (1 - squash) + half_plate + 0.005
    f_dn = 8
    f_lo = f_dn + P.get("press_frames", 26)
    f_up = f_lo + 14
    rigid = lv <= 0.05
    if rigid:
        # visible strain: the plate meets it, grinds down a few mm with a slight judder
        # while the object bulges, then it gives way and shatters
        contact = top + 0.02 + d + half_plate
        f_c = f_lo
        f_s = f_c + 36
        keys = [(1, 2.2), (f_dn, 2.2), (f_c, contact)]
        for q in range(1, 12):
            z = contact - 0.1 * d * q / 12 + (0.0025 if q % 2 else -0.0025)
            keys.append((f_c + 3 * q, z))
        keys += [(f_s + 6, low), (f_s + 20, low), (frames - 2, 2.2)]
        f_burst = f_s
    else:
        keys = [(1, 2.2), (f_dn, 2.2), (f_lo, low), (f_up, low), (76, 2.2)]
    for f, z in keys:
        plate.location.z = z
        plate.keyframe_insert("location", frame=f)
    obj_z = top + 0.24
    obj_z = top + d / 2 + 0.02
    o = bl.soft_shape(P["shape"], d, (0, 0, obj_z))
    if P["shape"] == "capsule":
        o.rotation_euler = (0, 1.5708, 0)   # lying down
    if P["shape"] == "torus":
        o.location.z = top + d * 0.2
    obj = o
    bl.smooth(obj)
    mat = bl.material("obj", P["color"], "jelly") if P["material"] == "jelly" else bl.textured("obj", P["material"])
    bl.assign(obj, mat)
    floor = bl.box("floor_col", (40, 40, 1), (0, 0, -0.5))
    floor.hide_render = True
    for c in (anvil, plate, floor):
        bl.collider(c, thickness=0.025, friction=3)
    if True:
        # 0% is modelled as an extremely stiff shell: it only gives a few millimetres
        k = 1.0 - lv if not rigid else 3.0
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
        sound, deform = ("metal" if rigid else "squish"), True
    # camera at anvil height so the gap between plate and anvil (the squash) is in view
    bl.camera((0.35, -4.4, top + 0.28), (0, 0, top + 0.45), lens=45)
    ev = [{"t": f_dn / 30, "kind": "whoosh", "intensity": .35}, {"t": f_lo / 30, "kind": "thud", "intensity": .7}]
    if rigid:
        ev.append({"t": f_lo / 30 + 0.3, "kind": "metal", "intensity": .3, "gain": .5})   # creak under load
        ev.append({"t": f_lo / 30 + 0.8, "kind": "crack", "intensity": .35, "gain": .5})
        bl.burst(obj, f_burst, (0, 0, top + d * 0.45), d * 0.42, obj.active_material, count=700, speed=3.6, shard=True)
        ev += bl.burst_events((f_burst - 1) / 30, kind="shatter")
    return {"track": [obj], "sound": sound, "deform": deform, "threshold": 0.9, "events": ev}
