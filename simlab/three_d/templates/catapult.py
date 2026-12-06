"""1 kg vs 100 kg dropped on a seesaw catapult: how far does the ball fly?
(rigid bodies + a hinge joint)"""
NAME = "catapult"
STAGE_FRAMES = 110
WEIGHTS = [1, 2, 5, 10, 25, 50, 100]


def sample_params(rng):
    from simlab.three_d import kit
    k = int(rng.integers(5, 7))
    ws = sorted(int(x) for x in rng.choice(WEIGHTS, size=k, replace=False))
    return {"weights": ws, "pal": kit.pal_param(rng), "arm": float(rng.uniform(1.6, 2.0)),
            "ball": str(rng.choice(["gold", "chrome", "glossy"])), "drop": float(rng.uniform(1.0, 1.5))}


def plan(P):
    return [{"frames": STAGE_FRAMES, "label": f"{w} kg", "sub": "", "w": w, "i": i} for i, w in enumerate(P["weights"])]


def facts(P):
    return {"stages": [s["label"] for s in plan(P)], "topic": "catapult"}


def build(P, shot, quality):
    import bpy
    from simlab.three_d import bl, kit
    pal = kit.setup(P, shot, quality)
    frames = shot["frames"]
    bl.rb_world(frames, substeps=40, iterations=30)
    kit.floor_col()
    A = P["arm"]
    hz = 0.35
    bpy.ops.mesh.primitive_cone_add(radius1=0.18, radius2=0.03, depth=hz, vertices=3, location=(0, 0, hz / 2))
    fulcrum = bpy.context.active_object
    fulcrum.rotation_euler = (1.5708, 0, 0)
    bl.assign(fulcrum, bl.textured("fulc", "chrome"))
    plank = bl.box("plank", (A, 0.3, 0.05), (0, 0, hz + 0.03), bevel=0.008)
    plank.rotation_euler = (0, 0.18, 0)          # light end (left) down, launch end ready
    bl.assign(plank, bl.material("plank", "#c48b5a", "plastic", rough=.55))
    bl.rb_add(plank, "ACTIVE", "BOX", mass=4.0, friction=.7, bounce=.05)
    anchor = bl.box("anchor", (0.05, 0.05, 0.05), (0, 0, hz + 0.03))
    anchor.hide_render = True
    bl.rb_add(anchor, "PASSIVE", "BOX")
    anchor.rigid_body.collision_collections[0] = False
    anchor.rigid_body.collision_collections[19] = True
    bpy.ops.object.empty_add(location=(0, 0, hz + 0.03))
    e = bpy.context.active_object
    bpy.ops.rigidbody.constraint_add(type="HINGE")
    e.rotation_euler = (1.5708, 0, 0)            # hinge axis along y
    e.rigid_body_constraint.object1 = anchor
    e.rigid_body_constraint.object2 = plank
    import math
    xl = -A / 2 + 0.15
    zl = hz + 0.03 + 0.18 * (A / 2 - 0.15) + 0.03
    ball = kit.sphere(0.09, (xl, 0, zl + 0.09), "ball")
    bl.assign(ball, bl.textured("b", P["ball"]) if P["ball"] != "glossy" else kit.mat_for(pal, shot["i"], "glossy", "b"))
    bl.rb_add(ball, "ACTIVE", "SPHERE", mass=0.5, friction=.6, bounce=.3)
    w = shot["w"]
    size = 0.16 * (w / 10) ** (1 / 3)
    wt = bl.box("weight", (size, size, size), (A / 2 - size / 2 - 0.05, 0, hz + 0.6 + P["drop"]), bevel=0.01)
    bl.assign(wt, bl.textured("w", "brushed"))
    bl.rb_add(wt, "ACTIVE", "BOX", mass=float(w), friction=.6, bounce=.05)
    kit.frame(-3.4, 1.4, 0.0, 2.6, lens=34, side=0.05)
    return {"track": [ball, wt, plank], "sound": "wood", "threshold": 1.0, "events": []}
