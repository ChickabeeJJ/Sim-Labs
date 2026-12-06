"""1 kg vs 100 kg dropped on a seesaw catapult: how far does the ball fly?
(rigid bodies + a hinge joint; the ball sits in a cup that is welded to the plank)"""
NAME = "catapult"
STAGE_FRAMES = 110
WEIGHTS = [1, 2, 5, 10, 25, 50, 100]


def sample_params(rng):
    from simlab.three_d import kit
    k = int(rng.integers(5, 7))
    ws = sorted(int(x) for x in rng.choice(WEIGHTS, size=k, replace=False))
    return {"weights": ws, "pal": kit.pal_param(rng), "arm": float(rng.uniform(1.6, 2.0)),
            "ball": str(rng.choice(["gold", "chrome", "glossy"])), "drop": float(rng.uniform(0.8, 1.2))}


def plan(P):
    return [{"frames": STAGE_FRAMES, "label": f"{w} kg", "sub": "", "w": w, "i": i} for i, w in enumerate(P["weights"])]


def facts(P):
    return {"stages": [s["label"] for s in plan(P)], "topic": "catapult"}


def _weld(a, b):
    import bpy
    bpy.ops.object.empty_add(location=b.location)
    e = bpy.context.active_object
    bpy.ops.rigidbody.constraint_add(type="FIXED")
    e.rigid_body_constraint.object1 = a
    e.rigid_body_constraint.object2 = b
    e.rigid_body_constraint.disable_collisions = True


def build(P, shot, quality):
    import math
    import bpy
    from simlab.three_d import bl, kit
    pal = kit.setup(P, shot, quality)
    frames = shot["frames"]
    bl.rb_world(frames, substeps=60, iterations=40)
    kit.floor_col()
    A = P["arm"]
    hz = 0.4
    tilt = -0.2                                  # left (cup) end down, right end up
    bpy.ops.mesh.primitive_cone_add(radius1=0.2, radius2=0.03, depth=hz - 0.03, vertices=4, location=(0, 0, (hz - 0.03) / 2))
    fulcrum = bpy.context.active_object
    bl.assign(fulcrum, bl.textured("fulc", "brushed"))
    pz = hz + 0.03
    plank = bl.box("plank", (A, 0.32, 0.05), (0, 0, pz), bevel=0.008)
    plank.rotation_euler = (0, tilt, 0)
    wood = bl.material("plank", "#c48b5a", "plastic", rough=.55)
    bl.assign(plank, wood)
    bl.rb_add(plank, "ACTIVE", "BOX", mass=3.0, friction=.8, bounce=.05)
    anchor = bl.box("anchor", (0.04, 0.04, 0.04), (0, 0, pz))
    anchor.hide_render = True
    bl.rb_add(anchor, "PASSIVE", "BOX")
    anchor.rigid_body.collision_collections[0] = False
    anchor.rigid_body.collision_collections[19] = True
    bpy.ops.object.empty_add(location=(0, 0, pz))
    e = bpy.context.active_object
    e.rotation_euler = (math.pi / 2, 0, 0)       # hinge axis along y
    bpy.ops.rigidbody.constraint_add(type="HINGE")
    e.rigid_body_constraint.object1 = anchor
    e.rigid_body_constraint.object2 = plank
    e.rigid_body_constraint.disable_collisions = True
    # cup at the low (left) end: back lip + front lip welded to the plank
    ca, sa = math.cos(tilt), math.sin(tilt)

    def on_plank(u, up):
        """world point at distance u along the plank (from the hinge, +x) and `up` above its top."""
        return (u * ca + up * sa, 0, pz - u * sa + up * ca)
    ux = -A / 2 + 0.08
    for name, u in (("lip_out", ux - 0.07), ("lip_in", ux + 0.16)):
        lip = bl.box(name, (0.03, 0.32, 0.09 if name == "lip_out" else 0.05), on_plank(u, 0.025 + (0.045 if name == "lip_out" else 0.025)), bevel=0.005)
        lip.rotation_euler = (0, tilt, 0)
        bl.assign(lip, wood)
        bl.rb_add(lip, "ACTIVE", "BOX", mass=0.1, friction=.6, bounce=.05)
        _weld(plank, lip)
    br = 0.08
    ball = kit.sphere(br, on_plank(ux + 0.045, 0.025 + br + 0.003), "ball")
    bl.assign(ball, bl.textured("b", P["ball"]) if P["ball"] != "glossy" else kit.mat_for(pal, shot["i"], "glossy", "b"))
    bl.rb_add(ball, "ACTIVE", "SPHERE", mass=0.3, friction=.6, bounce=.3, damping=(0.0, 0.05))
    w = shot["w"]
    size = 0.14 * (w / 10) ** (1 / 3)
    tip = on_plank(A / 2 - size / 2 - 0.04, 0)
    wt = bl.box("weight", (size, size, size), (tip[0], 0, tip[2] + 0.1 + size / 2 + P["drop"]), bevel=0.01)
    bl.assign(wt, bl.textured("w", "brushed") if not pal.get("metal") else bl.textured("w", "concrete"))
    bl.rb_add(wt, "ACTIVE", "BOX", mass=float(w), friction=.6, bounce=.05)
    kit.frame(-2.4, 1.3, 0.0, 3.2, lens=34, side=0.08)
    return {"track": [ball, wt, plank], "sound": "wood", "threshold": 1.0, "events": []}
