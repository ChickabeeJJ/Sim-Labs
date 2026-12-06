"""Which shape rolls fastest? Solid shapes race down the same slope side by side: rolling
speed depends on how the mass is spread (moment of inertia), so the sphere beats the
cylinder and the cube tumbles last."""
NAME = "shape_race"
SHAPES = ["sphere", "cylinder", "disc", "capsule", "cube"]


def sample_params(rng):
    from simlab.three_d import kit
    k = int(rng.integers(4, 6))
    return {"shapes": [str(x) for x in rng.permutation(SHAPES)[:k]], "pal": kit.pal_param(rng),
            "angle": float(rng.uniform(16, 24)), "material": str(rng.choice(["glossy", "metal"]))}


def plan(P):
    return [{"frames": 180, "label": "Which shape wins?", "sub": "", "single": True}]


def facts(P):
    return {"stages": [s.capitalize() for s in P["shapes"]], "topic": "rolling race"}


def build(P, shot, quality):
    import math
    import bpy
    from simlab.three_d import bl, kit
    pal = kit.setup(P, shot, quality)
    frames = shot["frames"]
    bl.rb_world(frames, substeps=40, iterations=20)
    kit.floor_col(friction=0.9)
    a = math.radians(P["angle"])
    L = 2.6
    n = len(P["shapes"])
    lane = 0.34
    W = n * lane
    ca, sa = math.cos(a), math.sin(a)
    slope = bl.box("slope", (L, W + 0.1, 0.06), (0, 0, L / 2 * sa + 0.0))
    slope.rotation_euler = (0, a, 0)                # +x end down
    bl.assign(slope, bl.material("sl", pal["cols"][-1] if not pal.get("metal") else "#8a8d94", "plastic", rough=.45))
    bl.rb_add(slope, "PASSIVE", "BOX", friction=1.0)
    lane_m = bl.material("lane", "#ffffff", "plastic", rough=.5)
    for i in range(n + 1):
        y = (i - n / 2) * lane
        st = bl.box(f"stripe{i}", (L, 0.012, 0.004), (0, y, L / 2 * sa + 0.031 * ca))
        st.rotation_euler = (0, a, 0)
        bl.assign(st, lane_m)

    def on_slope(u, up):
        """point at distance u down the slope from its centre, `up` above its top surface."""
        top = 0.03
        return (u * ca + (up + top) * sa, (up + top) * ca + L / 2 * sa - u * sa)
    u0 = -L / 2 + 0.25
    objs = []
    r = 0.1
    for i, s in enumerate(P["shapes"]):
        y = (i - (n - 1) / 2) * lane
        if s == "cube":
            x, z = on_slope(u0, 0.09 + 0.003)
        else:
            x, z = on_slope(u0, r + 0.003)
        if s == "sphere":
            o = kit.sphere(r, (x, y, z), s); shape = "SPHERE"
        elif s in ("cylinder", "disc"):
            dep = 0.2 if s == "cylinder" else 0.07
            bpy.ops.mesh.primitive_cylinder_add(radius=r, depth=dep, vertices=48, location=(x, y, z))
            o = bpy.context.active_object; o.rotation_euler = (math.pi / 2, 0, 0); shape = "CYLINDER"
            bl.smooth(o)
        elif s == "capsule":
            o = bl.soft_shape("capsule", 0.267, (x, y, z)); o.rotation_euler = (math.pi / 2, 0, 0); shape = "CAPSULE"
        else:
            o = bl.box(s, (0.18, 0.18, 0.18), (x, y, z), bevel=0.012); o.rotation_euler = (0, a, 0); shape = "BOX"
        bl.assign(o, bl.material(f"s{i}", pal["cols"][i % (len(pal["cols"]) - 1)], P["material"]))
        bl.rb_add(o, "ACTIVE", shape, mass=1.0, friction=1.0, bounce=0.05, damping=(0.0, 0.01))
        objs.append(o)
    # starting gate drops through the slope at t = 1 s
    gx, gz = on_slope(u0 + 0.16, 0.12)
    gate = bl.box("gate", (0.03, W + 0.1, 0.24), (gx, 0, gz))
    gate.rotation_euler = (0, a, 0)
    bl.assign(gate, bl.textured("gate", "chrome"))
    bl.rb_add(gate, "PASSIVE", "BOX")
    gate.rigid_body.kinematic = True
    gate.keyframe_insert("location", frame=1)
    gate.keyframe_insert("location", frame=29)
    gate.location = (gx - 0.3 * sa, 0, gz - 0.3 * ca)
    gate.keyframe_insert("location", frame=34)
    # run-out and a soft barrier at the end
    xe = L / 2 * ca + 2.0
    bar = bl.box("barrier", (0.15, W + 0.3, 0.3), (xe, 0, 0.15), bevel=0.03)
    bl.assign(bar, bl.material("bar", pal["cols"][0], "plastic", rough=.6))
    bl.rb_add(bar, "PASSIVE", "BOX", friction=.8, bounce=.05)
    kit.cam((xe + 1.6, -0.9, 1.35), (-0.2, 0, 0.45), lens=28)
    return {"track": objs, "sound": "wood", "threshold": 1.2, "events": [{"t": 1.0, "kind": "tick", "intensity": .8}]}
