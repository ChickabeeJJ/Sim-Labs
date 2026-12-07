"""Liquid poured onto a plate with 1 vs 64 holes (FLIP fluid)."""
NAME = "liquid_sieve"
STAGE_FRAMES = 100


def sample_params(rng):
    from simlab.three_d import kit
    sets = [[1, 4, 9, 16, 36, 64], [1, 2, 4, 16, 64], [1, 4, 16, 25, 49]]
    return {"holes": sets[int(rng.integers(len(sets)))], "pal": kit.pal_param(rng),
            "liq": str(rng.choice(["water", "honey", "milk", "slime", "chocolate"])), "vol": float(rng.uniform(0.3, 0.4))}


def plan(P):
    return [{"frames": STAGE_FRAMES, "label": f"{n} hole{'s' if n > 1 else ''}", "sub": "", "n": n, "i": i} for i, n in enumerate(P["holes"])]


def facts(P):
    return {"stages": [s["label"] for s in plan(P)], "topic": "sieve"}


def build(P, shot, quality):
    import math
    import bpy
    from simlab.three_d import bl, kit
    pal = kit.setup(P, shot, quality)
    frames = shot["frames"]
    dom = bl.fluid_domain((1.6, 1.2, 2.2), (0, 0, 1.1), frames, res=88 if quality == "final" else 48,
                          viscosity=bl.LIQUIDS[P["liq"]][2])
    bl.assign(dom, bl.liquid_material(P["liq"]))
    plate = bl.box("plate", (1.0, 1.0, 0.05), (0, 0, 0.75))
    n = shot["n"]
    k = int(round(math.sqrt(n)))
    rr = 0.32 / k * 0.42
    cutters = []
    for i in range(k):
        for j in range(max(1, n // k)):
            bpy.ops.mesh.primitive_cylinder_add(radius=rr, depth=0.2, vertices=24,
                                                location=((i - (k - 1) / 2) * 0.64 / k, (j - (max(1, n // k) - 1) / 2) * 0.64 / k, 0.75))
            cutters.append(bpy.context.active_object)
    if cutters:
        bpy.ops.object.select_all(action="DESELECT")
        for c in cutters[1:]:
            c.select_set(True)
        cutters[0].select_set(True)
        bpy.context.view_layer.objects.active = cutters[0]
        bpy.ops.object.join()
        cut = bpy.context.active_object
        b = plate.modifiers.new("holes", "BOOLEAN"); b.object = cut; b.operation = "DIFFERENCE"
        bpy.context.view_layer.objects.active = plate
        bpy.ops.object.modifier_apply(modifier="holes")
        bpy.data.objects.remove(cut)
    pm = bl.textured("plate", "brushed") if pal.get("metal") else kit.mat_for(pal, shot["i"], "plastic", "pl")
    bl.assign(plate, pm)
    for y in (-0.52, 0.52):
        leg = bl.box("leg", (1.0, 0.04, 0.75), (0, y, 0.375))
        bl.assign(leg, pm)
        bl.fluid_effector(leg)
    bl.fluid_effector(plate)
    floor = bl.box("fl", (1.6, 1.2, 0.05), (0, 0, -0.02))
    floor.hide_render = True
    bl.fluid_effector(floor)
    v = P["vol"]
    src = bl.box("src", (v * 1.6, v * 1.6, v), (0, 0, 1.45))
    bl.fluid_flow(src, "GEOMETRY")
    kit.cam((0.4, -3.6, 1.6), (0, 0, 0.6), lens=44)
    return {"track": [], "events": [{"t": 0.33, "kind": "splash", "intensity": .8}, {"t": 1.3, "kind": "splash", "intensity": .4}, {"t": 0.7, "kind": "whoosh", "intensity": .25}]}
