"""Water vs oil vs honey vs slime vs lava: the same block of liquid is released over
the same obstacle. Real FLIP fluid with viscosity."""
NAME = "liquid_types"
STAGE_FRAMES = 96
ALL = ["water", "milk", "oil", "juice", "honey", "chocolate", "slime", "paint", "lava", "mercury"]


def sample_params(rng):
    from simlab.three_d import kit
    k = int(rng.integers(5, 7))
    picks = ["water"] + [str(x) for x in rng.choice([a for a in ALL if a != "water"], size=k - 1, replace=False)]
    return {"liquids": picks, "pal": kit.pal_param(rng), "obstacle": str(rng.choice(["sphere", "steps", "cube", "spikes"])),
            "vol": float(rng.uniform(0.32, 0.42))}


def plan(P):
    return [{"frames": STAGE_FRAMES, "label": l.capitalize(), "sub": "", "liq": l, "i": i} for i, l in enumerate(P["liquids"])]


def facts(P):
    return {"stages": [s["label"] for s in plan(P)], "topic": "liquids"}


def build(P, shot, quality):
    import bpy
    from simlab.three_d import bl, kit
    pal = kit.setup(P, shot, quality)
    frames = shot["frames"]
    liq = shot["liq"]
    visc = bl.LIQUIDS[liq][2]
    dom = bl.fluid_domain((2.2, 1.2, 2.2), (0, 0, 1.08), frames, res=88 if quality == "final" else 48, viscosity=visc)
    bl.assign(dom, bl.liquid_material(liq))
    obs_m = bl.textured("obs", "concrete") if pal.get("metal") else bl.material("obs", "#f4f4f6" if not pal.get("dark") else "#3a3b44", "plastic", rough=.35)
    obs = []
    ob = P["obstacle"]
    if ob == "sphere":
        obs.append(kit.sphere(0.32, (0, 0, 0.32), "o"))
    elif ob == "cube":
        obs.append(bl.box("o", (0.55, 0.55, 0.55), (0, 0, 0.275), bevel=0.03))
    elif ob == "steps":
        obs += kit.stairs(n=4, step_w=0.25, step_h=0.16, width=0.9, name="s")
        for o in obs:
            o.location.x -= 0.4
    else:
        for i in range(5):
            bpy.ops.mesh.primitive_cone_add(radius1=0.07, radius2=0.01, depth=0.42, location=((i - 2) * 0.2, 0, 0.21), vertices=24)
            obs.append(bpy.context.active_object)
    floor = bl.box("fl", (2.2, 1.2, 0.05), (0, 0, -0.02))
    floor.hide_render = True
    for o in obs + [floor]:
        bl.assign(o, obs_m)
        bl.smooth(o)
        bl.fluid_effector(o)
    v = P["vol"]
    src = bl.box("src", (v, v, v * 1.4), (-0.1 if ob != "steps" else -0.45, 0, 1.45))
    bl.fluid_flow(src, "GEOMETRY")
    kit.cam((0.2, -4.0, 1.25), (0, 0, 0.55), lens=44)
    snd = {"lava": "thud", "mercury": "metal"}.get(liq, "squish")
    ev = [{"t": 0.42, "kind": "splash", "intensity": 0.8}, {"t": 0.75, "kind": "splash", "intensity": 0.35},
          {"t": 1.2, "kind": "splash", "intensity": 0.2}] if snd == "squish" else [{"t": 0.42, "kind": snd, "intensity": 0.7}]
    return {"track": [], "events": ev}
