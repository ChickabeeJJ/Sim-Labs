"""Dam break: a wall of water is released into 0 vs 12 pillars (FLIP fluid)."""
NAME = "dam_break"
STAGE_FRAMES = 105


def sample_params(rng):
    from simlab.three_d import kit
    sets = [[0, 1, 3, 6, 12], [0, 2, 4, 8, 16], [0, 1, 2, 5, 10]]
    return {"pillars": sets[int(rng.integers(len(sets)))], "pal": kit.pal_param(rng),
            "liq": str(rng.choice(["water", "water", "water", "slime", "chocolate"])), "height": float(rng.uniform(0.7, 1.0))}


def plan(P):
    return [{"frames": STAGE_FRAMES, "label": f"{n} pillar{'s' if n != 1 else ''}", "sub": "", "n": n, "i": i} for i, n in enumerate(P["pillars"])]


def facts(P):
    return {"stages": [s["label"] for s in plan(P)], "topic": "dam break"}


def build(P, shot, quality):
    import math
    import bpy
    from simlab.three_d import bl, kit
    pal = kit.setup(P, shot, quality)
    frames = shot["frames"]
    Lx, Ly, Lz = 2.6, 0.9, 1.3
    dom = bl.fluid_domain((Lx, Ly, Lz), (0, 0, Lz / 2), frames, res=96 if quality == "final" else 52,
                          viscosity=bl.LIQUIDS[P["liq"]][2])
    bl.assign(dom, bl.liquid_material(P["liq"]))
    tank_m = bl.material("tank", "#f4f8ff", "glossy", rough=0.02)
    bl._inp(tank_m.node_tree.nodes.get("Principled BSDF"), "Alpha", 0.1)
    for y in (-Ly / 2 - 0.01, Ly / 2 + 0.01):
        w = bl.box("glasswall", (Lx, 0.02, Lz), (0, y, Lz / 2))
        bl.assign(w, tank_m)
    base = bl.box("base", (Lx + 0.1, Ly + 0.1, 0.04), (0, 0, -0.02))
    bl.assign(base, kit.mat_for(pal, 5, "plastic", "b"))
    n = shot["n"]
    pm = bl.textured("pil", "marble") if pal.get("metal") else kit.mat_for(pal, shot["i"], "ceramic", "pil")
    for k in range(n):
        cols = max(1, math.ceil(n / 3))
        i, j = divmod(k, 3)
        x = 0.0 + i * (1.0 / max(1, cols)) - 0.1
        y = (j - 1) * 0.26 if n > 1 else 0
        bpy.ops.mesh.primitive_cylinder_add(radius=0.07, depth=0.7, vertices=32, location=(x, y, 0.35))
        p = bpy.context.active_object
        bl.smooth(p)
        bl.assign(p, pm)
        bl.fluid_effector(p)
    h = P["height"]
    src = bl.box("src", (0.6, Ly - 0.02, h), (-Lx / 2 + 0.31, 0, h / 2 + 0.01))
    bl.fluid_flow(src, "GEOMETRY")
    kit.frame(-1.35, 1.35, 0.0, 1.0, lens=34, tilt=0.3)
    return {"track": [], "events": [{"t": 0.1, "kind": "whoosh", "intensity": .5}, {"t": 0.7, "kind": "splash", "intensity": .8}, {"t": 1.3, "kind": "splash", "intensity": .4}]}
