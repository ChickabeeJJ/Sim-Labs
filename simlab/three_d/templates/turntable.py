"""0 vs 120 rpm: the same blocks on a turntable spinning faster and faster. Friction holds
them until the centripetal force needed (m w^2 r) beats it and they fly off."""
NAME = "turntable"
STAGE_FRAMES = 105


def sample_params(rng):
    from simlab.three_d import kit
    sets = [[0, 15, 30, 60, 90, 120], [0, 20, 40, 80, 160], [0, 10, 25, 50, 100]]
    return {"rpms": sets[int(rng.integers(len(sets)))], "pal": kit.pal_param(rng),
            "items": str(rng.choice(["cubes", "spheres", "cylinders", "mixed"])), "rings": int(rng.integers(2, 4))}


def plan(P):
    return [{"frames": STAGE_FRAMES, "label": f"{r} rpm", "sub": "", "rpm": r, "i": i} for i, r in enumerate(P["rpms"])]


def facts(P):
    return {"stages": [s["label"] for s in plan(P)], "topic": "spin"}


def build(P, shot, quality):
    import math
    import bpy
    from simlab.three_d import bl, kit
    pal = kit.setup(P, shot, quality)
    frames = shot["frames"]
    bl.rb_world(frames, substeps=30, iterations=20)
    kit.floor_col()
    R = 0.85
    bpy.ops.mesh.primitive_cylinder_add(radius=R, depth=0.08, vertices=96, location=(0, 0, 0.3))
    plate = bpy.context.active_object
    bl.smooth(plate)
    bl.assign(plate, bl.textured("plate", "marble") if not pal.get("dark") else bl.textured("plate", "brushed"))
    bpy.ops.mesh.primitive_cylinder_add(radius=0.12, depth=0.26, vertices=48, location=(0, 0, 0.13))
    base = bpy.context.active_object
    bl.assign(base, bl.textured("base", "chrome"))
    bl.rb_add(plate, "PASSIVE", "CYLINDER", friction=.55)
    plate.rigid_body.kinematic = True
    w = shot["rpm"] * 2 * math.pi / 60
    # spin up over the first second, then hold speed (keyframed every frame)
    ang = 0.0
    for f in range(1, frames + 1):
        t = (f - 1) / 30
        wt = w * min(1.0, t / 1.2)
        plate.rotation_euler = (0, 0, ang)
        plate.keyframe_insert("rotation_euler", frame=f)
        ang += wt / 30
    items = []
    cols = pal["cols"]
    k = 0
    for ring in range(P["rings"]):
        rr = 0.2 + ring * 0.25
        n = 4 + ring * 4
        for j in range(n):
            a = 2 * math.pi * j / n + ring * 0.3
            loc = (rr * math.cos(a), rr * math.sin(a), 0.34 + 0.07)
            kind = P["items"] if P["items"] != "mixed" else ["cubes", "spheres", "cylinders"][k % 3]
            if kind == "spheres":
                o = kit.sphere(0.06, loc, f"it{k}", seg=24); shape = "SPHERE"
            elif kind == "cylinders":
                bpy.ops.mesh.primitive_cylinder_add(radius=0.06, depth=0.12, vertices=32, location=loc)
                o = bpy.context.active_object; bl.smooth(o); shape = "CYLINDER"
            else:
                o = bl.box(f"it{k}", (0.12, 0.12, 0.12), loc, bevel=0.008); shape = "BOX"
            o.location.z = 0.34 + 0.061
            o.rotation_euler = (0, 0, a)
            bl.assign(o, bl.material(f"it{k}", cols[ring % len(cols)], "glossy"))
            bl.rb_add(o, "ACTIVE", shape, mass=0.3, friction=.5, bounce=.1, damping=(0.05, 0.3 if kind == "spheres" else 0.1))
            items.append(o)
            k += 1
    kit.cam((0.0, -3.4, 2.4), (0, 0, 0.25), lens=40)
    return {"track": items, "sound": "wood", "threshold": 1.0, "max_per_frame": 6, "events": []}
