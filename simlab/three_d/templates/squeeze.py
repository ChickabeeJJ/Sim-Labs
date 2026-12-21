"""0% vs 100% soft: a gold/chrome/glass capsule drops onto a marble ring or a
concrete block with a hole. Rigid stays stuck; softer ones squeeze through.
Studio look: grey backdrop, concrete pedestal, marble, polished metal.

Rigged outcome (owner rule, like the trend videos): below 75 % it can never get through
(hidden plug in each ring), 75 % is the sweet spot that squeezes through every ring, and
100 % is too soft - it bursts on the first ring."""
NAME = "squeeze"
STAGE_FRAMES = 96

BGS = ["#b8b8bb", "#c9c7c2", "#a9abb0", "#d6d4cf"]


def sample_params(rng):
    sets = [[0, 25, 50, 75, 100]]
    return {"levels": sets[int(rng.integers(len(sets)))], "bg": int(rng.integers(len(BGS))),
            "obstacle": str(rng.choice(["ring", "rings2", "rings3"])),
            "shape": str(rng.choice(["capsule", "sphere", "cube", "cylinder"])),
            "material": str(rng.choice(["gold", "chrome", "gold", "glass"])),
            "ring_mat": str(rng.choice(["marble", "concrete", "chrome"])), "cam_x": float(rng.uniform(-.4, .4)),
            "ring_t": float(rng.uniform(0.07, 0.12)), "drop_extra": float(rng.uniform(0.0, 0.5)),
            "obj_k": float(rng.uniform(0.9, 1.12))}


def plan(P):
    # the 75 % stage gets extra time to squeeze through every ring
    return [{"frames": STAGE_FRAMES + (12 if lv == 75 else 0), "label": f"{lv}% Soft", "sub": "", "level": lv}
            for lv in P["levels"]]


def facts(P):
    return {"levels": P["levels"], "obstacle": P["obstacle"], "shape": P["shape"], "material": P["material"]}


def build(P, shot, quality):
    import bpy
    from simlab.three_d import bl

    frames = shot["frames"]
    lv = shot["level"] / 100.0
    bl.reset(frames=frames, samples=14, quality=quality)
    bl.studio(BGS[P["bg"]], light="soft", world_strength=0.5)
    colliders = []
    # concrete pedestal (with a hole for the 'hole' variant)
    ped_top = 0.9
    ped = bl.box("pedestal", (0.9, 0.9, ped_top), (0, 0, ped_top / 2), bevel=0.01)
    bl.assign(ped, bl.textured("concrete", "concrete"))
    hole_r = 0.15
    if P["obstacle"] == "hole":
        bpy.ops.mesh.primitive_cylinder_add(radius=hole_r, depth=1.0, location=(0, 0, ped_top), vertices=64)
        cutter = bpy.context.active_object
        mod = ped.modifiers.new("hole", "BOOLEAN")
        mod.object = cutter
        mod.operation = "DIFFERENCE"
        bpy.context.view_layer.objects.active = ped
        for m in list(ped.modifiers):
            bpy.ops.object.modifier_apply(modifier=m.name)
        bpy.data.objects.remove(cutter)
        drop_z = ped_top + 0.9
    else:
        n_rings = {"rings3": 3, "rings2": 2}.get(P["obstacle"], 1)
        rmat = bl.textured("ring", P["ring_mat"])
        for i in range(n_rings):
            z = ped_top + 0.55 + (n_rings - 1 - i) * 0.42
            bpy.ops.mesh.primitive_torus_add(major_radius=0.27 + 0.03 * (n_rings - 1 - i),  # top ring widest
                                             minor_radius=P.get("ring_t", 0.1), location=(0, 0, z), major_segments=72, minor_segments=24)
            ring = bpy.context.active_object
            bl.smooth(ring)
            bl.assign(ring, rmat)
            colliders.append(ring)
            if lv < 0.749:
                # the rig: an invisible plug in the hole, so nothing below 75 % ever gets through
                bpy.ops.mesh.primitive_cylinder_add(radius=0.27 + 0.03 * (n_rings - 1 - i) - 0.6 * P.get("ring_t", 0.1),
                                                    depth=0.02, location=(0, 0, z), vertices=48)
                plug = bpy.context.active_object
                plug.hide_render = True
                colliders.append(plug)
        top_z = ped_top + 0.55 + (n_rings - 1) * 0.42
        drop_z = ped_top + 1.35 + (n_rings - 1) * 0.42 + P.get("drop_extra", 0.0)
    bl.smooth(ped)
    colliders.append(ped)
    floor = bl.box("floor_col", (40, 40, 1), (0, 0, -0.5))
    floor.hide_render = True
    colliders.append(floor)

    r = (0.23 if P["obstacle"] == "ring" else 0.21) * P.get("obj_k", 1.0)
    if P["shape"] in ("cube", "cylinder"):
        obj = bl.soft_shape(P["shape"], 2 * r * (0.92 if P["shape"] == "cube" else 1.0), (0, 0, drop_z))
    else:
        bpy.ops.mesh.primitive_uv_sphere_add(radius=r, segments=40, ring_count=24, location=(0, 0, drop_z))
        obj = bpy.context.active_object
    if P["shape"] == "capsule":
        # stretch the cylinder part only: move upper/lower hemispheres apart
        import bmesh
        me = obj.data
        bm = bmesh.new()
        bm.from_mesh(me)
        for v in bm.verts:
            v.co.z += 0.16 if v.co.z > 0 else -0.16
        bm.to_mesh(me)
        bm.free()
    bl.smooth(obj)
    if P["material"] == "glass":
        mat = bl.material("obj", "#ffffff", "glass")
    else:
        mat = bl.textured("obj", P["material"])
    bl.assign(obj, mat)

    if lv <= 0.001:
        bl.rb_world(frames, substeps=20)
        for c in colliders:
            bl.rb_add(c, "PASSIVE", "MESH", friction=.5, margin=0.002)
        bl.rb_add(obj, "ACTIVE", "CONVEX_HULL", mass=2.0, friction=.4, bounce=.2, damping=(0.05, 0.3))
        sound, deform, th = ("glass" if P["material"] == "glass" else "metal"), False, 1.2
    else:
        for c in colliders:
            c.modifiers.new("col", "COLLISION")
            c.collision.thickness_outer = 0.008
            c.collision.cloth_friction = 2
        k = 1.0 - lv
        cl = obj.modifiers.new("cloth", "CLOTH")
        s = cl.settings
        s.quality = 12
        s.mass = 0.12
        s.air_damping = 0.5
        s.tension_stiffness = 0.8 + 60 * k ** 2
        s.compression_stiffness = 0.8 + 60 * k ** 2
        s.shear_stiffness = 0.5 + 30 * k ** 2
        s.bending_stiffness = 0.02 + 4 * k ** 2
        s.tension_damping = 4 + 15 * k
        s.use_pressure = True
        s.uniform_pressure_force = 0.3 + 9 * k ** 2
        cs = cl.collision_settings
        cs.distance_min = 0.006
        cs.use_self_collision = False
        if abs(lv - 0.75) < 0.01:
            # the sweet spot: extra pull so it reliably squeezes all the way through every ring
            s.effector_weights.gravity = 2.6
        cl.point_cache.frame_start = 1
        cl.point_cache.frame_end = frames
        sub = obj.modifiers.new("smooth", "SUBSURF")
        sub.levels = 1
        sub.render_levels = 1
        sound, deform, th = "squish", True, 0.9
    events = []
    if lv >= 0.999 and P["obstacle"] != "hole":
        # too soft: it bursts the moment it lands on the first ring
        half = r + (0.16 if P["shape"] == "capsule" else 0.0)
        fall = max(0.05, drop_z - (top_z + P.get("ring_t", 0.1)) - half)
        t_hit = (2 * fall / 9.81) ** 0.5
        f_b = int((t_hit + 0.06) * 30) + 1
        bl.burst(obj, f_b, (0, 0, top_z + half * 0.6), r * 0.9, obj.active_material, count=900, speed=2.6,
                 shard=P["material"] == "glass")
        events += bl.burst_events((f_b - 1) / 30, kind="shatter" if P["material"] == "glass" else "squish")
    if P["obstacle"] in ("rings2", "rings3"):
        bl.camera((P["cam_x"], -5.3, ped_top + 1.15), (0, 0, ped_top + 0.8), lens=50)   # headroom: object on top ring clears the label
    else:
        bl.camera((P["cam_x"], -3.9, ped_top + 0.75), (0, 0, ped_top + 0.35), lens=50)
    return {"track": [obj], "sound": sound, "deform": deform, "threshold": th, "events": events}
