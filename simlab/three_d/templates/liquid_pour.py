"""Pouring water vs oil vs honey vs slime into the same glass (FLIP fluid with viscosity)."""
NAME = "liquid_pour"
STAGE_FRAMES = 110
ALL = ["water", "honey", "chocolate", "slime", "mercury", "milk"]


def sample_params(rng):
    from simlab.three_d import kit
    thick = str(rng.choice(["honey", "slime"]))           # one or the other per video
    picks = ["water"] + [str(x) for x in rng.permutation([a for a in ALL if a not in ("water", "honey", "slime")] + [thick])]
    return {"liquids": picks, "pal": kit.pal_param(rng), "glass": str(rng.choice(["cylinder", "wide", "tall"])),
            "rate": float(rng.uniform(1.6, 2.4))}


def plan(P):
    return [{"frames": STAGE_FRAMES, "label": l.capitalize(), "sub": "", "liq": l, "i": i} for i, l in enumerate(P["liquids"])]


def facts(P):
    return {"stages": [s["label"] for s in plan(P)], "topic": "pouring"}


def build(P, shot, quality):
    import bpy
    from simlab.three_d import bl, kit
    pal = kit.setup(P, shot, quality)
    frames = shot["frames"]
    liq = shot["liq"]
    dom = bl.fluid_domain((1.6, 1.2, 1.5), (0, 0, 0.75), frames, res=120 if quality == "final" else 72,
                          viscosity=bl.LIQUIDS[liq][2], open_borders=False)
    bl.assign(dom, bl.liquid_material(liq))
    r, h = {"cylinder": (0.26, 0.6), "wide": (0.34, 0.45), "tall": (0.2, 0.8)}[P["glass"]]
    bpy.ops.mesh.primitive_cylinder_add(radius=r, depth=h, vertices=64, location=(0, 0, h / 2))
    g = bpy.context.active_object
    import bmesh
    bpy.ops.object.mode_set(mode="EDIT")
    bm = bmesh.from_edit_mesh(g.data)
    bmesh.ops.delete(bm, geom=[f for f in bm.faces if f.normal.z > 0.9], context="FACES")
    bmesh.update_edit_mesh(g.data)
    bpy.ops.object.mode_set(mode="OBJECT")
    sol = g.modifiers.new("t", "SOLIDIFY"); sol.thickness = 0.05
    bpy.ops.object.modifier_apply(modifier="t")
    bl.smooth(g)
    gm = bl.material("glass", "#f4f8ff", "glossy", rough=0.02)
    bl._inp(gm.node_tree.nodes.get("Principled BSDF"), "Alpha", 0.15)
    bl.assign(g, gm)
    bl.fluid_effector(g)
    floor = bl.box("fl", (1.6, 1.2, 0.05), (0, 0, -0.02))
    floor.hide_render = True
    bl.fluid_effector(floor)
    # inflow spout: on for the first 2.3 s
    # lower, wider, slower spout: a calm stream that lands in the glass instead of splashing out
    bpy.ops.mesh.primitive_cylinder_add(radius=0.06, depth=0.08, location=(0.04, 0, 1.3))
    sp = bpy.context.active_object
    mod = bl.fluid_flow(sp, "INFLOW", velocity=(0, 0, -0.6 * P["rate"]))
    fs = mod.flow_settings
    key = "use_inflow" if hasattr(fs, "use_inflow") else "use_flow"
    setattr(fs, key, True)
    fs.keyframe_insert(key, frame=1)
    fs.keyframe_insert(key, frame=69)
    setattr(fs, key, False)
    fs.keyframe_insert(key, frame=70)
    kit.cam((0.2, -3.2, 0.95), (0, 0, 0.62), lens=46)
    ev = [{"t": 0.45 + k * 0.5, "kind": "pour", "intensity": 0.6 - k * 0.05} for k in range(4)]
    ev.append({"t": 0.45, "kind": "splash", "intensity": 0.6})
    return {"track": [], "events": ev}
