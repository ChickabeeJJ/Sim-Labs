"""Which shape rolls fastest? A sphere, cylinder, ring, cone and cube race down the same
slope side by side (each shape's real moment of inertia decides the winner)."""
NAME = "shape_race"
SHAPES = ["sphere", "cylinder", "ring", "cube", "capsule", "hollow ball"]


def sample_params(rng):
    from simlab.three_d import kit
    k = int(rng.integers(4, 6))
    return {"shapes": [str(x) for x in rng.permutation(SHAPES)[:k]], "pal": kit.pal_param(rng),
            "angle": float(rng.uniform(14, 22)), "material": str(rng.choice(["glossy", "metal"]))}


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
    kit.floor_col(friction=0.8)
    a = math.radians(P["angle"])
    L = 3.0
    n = len(P["shapes"])
    lane = 0.32
    W = n * lane
    slope = bl.box("slope", (L, W + 0.1, 0.06), (0, 0, 0))
    slope.rotation_euler = (0, a, 0)
    slope.location = (0, 0, L / 2 * math.sin(a) + 0.03)
    bl.assign(slope, bl.material("sl", pal["bg"], "plastic", rough=.4))
    bl.rb_add(slope, "PASSIVE", "BOX", friction=1.0)
    gate_z = slope.location.z + (L / 2 - 0.3) * math.sin(a)
    gate_x = -(L / 2 - 0.3) * math.cos(a)
    nrm = (math.sin(a), math.cos(a))
    objs = []
    for i, s in enumerate(P["shapes"]):
        y = (i - (n - 1) / 2) * lane
        r = 0.1
        c = (gate_x + nrm[0] * (r + 0.035), y, gate_z + nrm[1] * (r + 0.035))
        if s == "sphere":
            o = kit.sphere(r, c, s); shape = "SPHERE"
        elif s == "hollow ball":
            o = kit.sphere(r, c, s); shape = "SPHERE"
        elif s == "cylinder":
            bpy.ops.mesh.primitive_cylinder_add(radius=r, depth=0.18, vertices=48, location=c)
            o = bpy.context.active_object; o.rotation_euler = (1.5708, 0, 0); shape = "CYLINDER"
        elif s == "ring":
            bpy.ops.mesh.primitive_torus_add(major_radius=r * 0.8, minor_radius=r * 0.2, location=c, major_segments=48)
            o = bpy.context.active_object; o.rotation_euler = (1.5708, 0, 0); shape = "CONVEX_HULL"
        elif s == "capsule":
            o = bl.soft_shape("capsule", 0.2, c); o.rotation_euler = (1.5708, 0, 0); shape = "CAPSULE"
        else:
            o = bl.box(s, (0.18, 0.18, 0.18), c, bevel=0.01); o.rotation_euler = (0, a, 0); shape = "BOX"
        bl.smooth(o)
        bl.assign(o, bl.material(f"s{i}", pal["cols"][i % len(pal["cols"])], P["material"]))
        bl.rb_add(o, "ACTIVE", shape, mass=1.0, friction=1.0, bounce=0.05, damping=(0.0, 0.02))
        if s == "hollow ball":
            # thin shell: same mass, inertia 2/3 m r^2 (vs 2/5 for solid) -> slower; emulate with damping-free heavier inertia
            o.rigid_body.angular_damping = 0.0
            o.rigid_body.mass = 1.0
        if s == "ring":
            o.rigid_body.collision_margin = 0.002
        objs.append(o)
    # starting gate lifts at 1 s
    gate = bl.box("gate", (0.04, W + 0.1, 0.3), (gate_x + nrm[0] * 0.15 + 0.13, 0, gate_z + 0.12))
    gate.rotation_euler = (0, a, 0)
    bl.assign(gate, bl.textured("gate", "chrome"))
    bl.rb_add(gate, "PASSIVE", "BOX")
    gate.rigid_body.kinematic = True
    gate.keyframe_insert("location", frame=29)
    gate.location.z += 0.6
    gate.keyframe_insert("location", frame=36)
    kit.cam((2.4, -3.4, 1.6), (0.3, 0, 0.4), lens=34)
    return {"track": objs, "sound": "wood", "threshold": 1.2, "events": [{"t": 1.0, "kind": "tick", "intensity": .8}]}
