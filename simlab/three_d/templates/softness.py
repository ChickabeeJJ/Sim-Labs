"""0% vs 100% softness: the same shape dropped with increasing softness.
0% is a rigid body; the rest are pressurised cloth (true soft-body look)."""
NAME = "softness"
STAGE_FRAMES = 84

PALETTES = [
    {"bg": "#d9dbe0", "obj": ["#ff6b9a", "#ff9e6b", "#ffd36b", "#7de0a6", "#6bc4ff"]},
    {"bg": "#1c1d22", "obj": ["#ff5fa2", "#b388ff", "#5ad1ff", "#64ffda", "#ffd166"]},
    {"bg": "#f0ebe3", "obj": ["#ef476f", "#f78c6b", "#ffd166", "#06d6a0", "#118ab2"]},
    {"bg": "#e9e6f2", "obj": ["#9b5de5", "#f15bb5", "#fee440", "#00bbf9", "#00f5d4"]},
    {"bg": "#b8b8bb", "obj": ["gold"], "luxe": True},
    {"bg": "#c9c7c2", "obj": ["chrome"], "luxe": True},
]


def sample_params(rng):
    sets = [[0, 25, 50, 75, 100]]
    return {"levels": sets[int(rng.integers(len(sets)))], "palette": int(rng.integers(len(PALETTES))),
            "shape": str(rng.choice(["cube", "sphere", "capsule", "torus", "cylinder"])),
            "obstacle": str(rng.choice(["spikes", "spikes", "pins", "wedge", "bars", "floor", "edge"])),
            "n_spikes": int(rng.integers(3, 7)), "spin": float(rng.uniform(-0.4, 0.4)),
            "material": str(rng.choice(["jelly", "glossy", "rubber"])), "height": float(rng.uniform(1.4, 1.7))}


def plan(P):
    return [{"frames": STAGE_FRAMES, "label": f"{lv}% softness", "sub": "", "level": lv, "i": i}
            for i, lv in enumerate(P["levels"])]


def facts(P):
    return {"levels": P["levels"], "shape": P["shape"], "obstacle": P["obstacle"]}


def build(P, shot, quality):
    import bpy
    from simlab.three_d import bl

    pal = PALETTES[P["palette"]]
    frames = shot["frames"]
    lv = shot["level"] / 100.0
    bl.reset(frames=frames, samples=48, quality=quality)
    dark = pal["bg"] < "#5"
    bl.studio(pal["bg"], light="dramatic" if dark else "soft")
    luxe = pal.get("luxe", False)
    obst_mat = bl.textured("obst", "concrete") if luxe else bl.material("obst", "#f4f4f6" if not dark else "#3a3b44", "plastic", rough=.35)
    colliders = []
    ob = P["obstacle"]
    if ob == "spikes":
        n = P.get("n_spikes", 4)
        for i in range(n):
            x = (i - (n - 1) / 2) * (1.1 / max(n, 2))
            bpy.ops.mesh.primitive_cone_add(radius1=0.09, radius2=0.012, depth=0.5, location=(x, 0, 0.25), vertices=32)
            colliders.append(bpy.context.active_object)
    elif ob == "pins":          # bed of nails
        for i in range(5):
            for j in range(3):
                bpy.ops.mesh.primitive_cylinder_add(radius=0.018, depth=0.35, location=((i - 2) * 0.16, (j - 1) * 0.16, 0.175), vertices=16)
                colliders.append(bpy.context.active_object)
    elif ob == "wedge":         # a knife edge
        bpy.ops.mesh.primitive_cylinder_add(radius=0.25, depth=1.2, vertices=3, location=(0, 0, 0.25))
        w = bpy.context.active_object
        w.rotation_euler = (0, 1.5708, 0)
        w.rotation_euler.rotate_axis("Z", 1.5708)
        bpy.ops.object.transform_apply(rotation=True)
        w.location.z = 0.125
        colliders.append(w)
    elif ob == "bars":
        for i, x in enumerate((-0.3, 0.0, 0.3)):
            bpy.ops.mesh.primitive_cylinder_add(radius=0.05, depth=1.4, location=(x, 0, 0.45), vertices=32)
            bar = bpy.context.active_object
            bar.rotation_euler = (1.5708, 0, 0)
            colliders.append(bar)
    elif ob == "stairs":
        for i in range(4):
            colliders.append(bl.box(f"step{i}", (1.6, 0.45, 0.25 * (4 - i)), (0, -0.9 + i * 0.45, 0.125 * (4 - i))))
    elif ob == "edge":
        colliders.append(bl.box("ledge", (0.9, 0.9, 0.7), (-0.55, 0, 0.35), bevel=0.02))
    for o in colliders:
        bl.assign(o, obst_mat)
        bl.smooth(o)
    floor = bl.box("floor_col", (40, 40, 1), (0, 0, -0.5))
    floor.hide_render = True
    colliders.append(floor)

    x0 = 0.0 if P["obstacle"] != "stairs" else 0.0
    y0 = 0.0 if P["obstacle"] != "stairs" else 0.55
    z0 = P["height"]
    bl.soft_shape(P["shape"], 0.62, (x0, y0, z0))
    obj = bpy.context.active_object
    obj.rotation_euler = (0.05, 0.08, P.get("spin", 0.1))
    bl.smooth(obj)
    color = pal["obj"][shot["i"] % len(pal["obj"])]
    bl.assign(obj, bl.textured("soft", color) if luxe else bl.material("soft", color, P["material"]))

    if lv <= 0.001:
        bl.rb_world(frames, substeps=20)
        for cobj in colliders:
            bl.rb_add(cobj, "PASSIVE", "MESH", friction=.6)
        bl.rb_add(obj, "ACTIVE", "CONVEX_HULL", mass=1.0, friction=1.0, bounce=.05, damping=(0.3, 0.8))
        sound, deform, th = "thud", False, 1.5
    else:
        for cobj in colliders:
            bl.collider(cobj, thickness=0.025, friction=8)
        k = 1.0 - lv
        cl = obj.modifiers.new("cloth", "CLOTH")
        s = cl.settings
        s.quality = 16
        s.mass = 0.05
        s.air_damping = 1.0
        s.tension_stiffness = 0.6 + 40 * k ** 3
        s.compression_stiffness = 0.6 + 40 * k ** 3
        s.shear_stiffness = 0.5 + 20 * k ** 3
        s.bending_stiffness = 0.01 + 4 * k ** 3
        s.tension_damping = 5 + 20 * k
        s.compression_damping = 5 + 20 * k
        s.bending_damping = 0.5
        s.use_pressure = True
        s.uniform_pressure_force = 0.4 + 9 * k ** 2
        s.pressure_factor = 1.0
        cs = cl.collision_settings
        cs.distance_min = 0.015
        cs.collision_quality = 4
        cs.use_self_collision = lv > 0.6
        cs.self_distance_min = 0.006
        cl.point_cache.frame_start = 1
        cl.point_cache.frame_end = frames
        sub = obj.modifiers.new("smooth", "SUBSURF")
        sub.levels = 1
        sub.render_levels = 1
        sound, deform, th = "squish", True, 1.0

    events = []
    if lv >= 0.999 and P["obstacle"] in ("spikes", "pins", "wedge"):
        # payoff: only sharp obstacles burst it, and only at 100%
        h = {"spikes": 0.5, "pins": 0.35, "wedge": 0.4, "bars": 0.5, "floor": 0.0, "edge": 0.7, "stairs": 0.25}[P["obstacle"]]
        half = {"capsule": 0.39, "torus": 0.1, "cylinder": 0.28}.get(P["shape"], 0.31)
        t_hit = ((2 * max(0.05, z0 - half - h)) / 9.81) ** 0.5
        f_b = int((t_hit + 0.1) * 30) + 1
        bl.burst(obj, f_b, (x0, y0, h + half * 0.8), half * 0.8, obj.active_material, count=900, speed=3.0)
        events += bl.burst_events((f_b - 1) / 30)
    bl.camera((0.2, -4.3, 1.35), (0, 0, 0.55), lens=48)
    return {"track": [obj], "sound": sound, "deform": deform, "threshold": th, "events": events}
