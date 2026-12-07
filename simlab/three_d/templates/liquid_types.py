"""Water vs honey vs chocolate vs slime vs lava vs mercury: the same block of liquid is released over
the same obstacle. Real FLIP fluid with viscosity."""
NAME = "liquid_types"
STAGE_FRAMES = 96
ALL = ["water", "honey", "chocolate", "slime", "lava", "mercury"]
SWAP = ("honey", "slime")          # one or the other per video, never both
ORDER = {"water": 0, "mercury": 1, "chocolate": 2, "honey": 3, "slime": 4, "lava": 5}


def sample_params(rng):
    from simlab.three_d import kit
    thick = str(rng.choice(SWAP))
    picks = ["water"] + [str(x) for x in rng.permutation([a for a in ALL if a != "water" and (a not in SWAP or a == thick)])]
    if rng.random() < 0.5:                       # thin -> thick, or random order
        picks.sort(key=ORDER.get)
    ob = "cube" if "lava" in picks else str(rng.choice(["sphere", "steps", "cube", "spikes"]))
    return {"liquids": picks, "pal": kit.pal_param(rng), "obstacle": ob,
            "vol": float(rng.uniform(0.24, 0.3))}


def plan(P):
    return [{"frames": STAGE_FRAMES if l in ("water", "mercury") else 130, "label": l.capitalize(), "sub": "", "liq": l, "i": i, "dark": l == "lava" or None}
            for i, l in enumerate(P["liquids"])]


def facts(P):
    return {"stages": [s["label"] for s in plan(P)], "topic": "liquids"}


def ob_is_cube_wood(P):
    return P["obstacle"] == "cube" and "lava" in P["liquids"]


def build(P, shot, quality):
    import bpy
    from simlab.three_d import bl, kit
    pal = kit.setup(P, shot, quality)
    frames = shot["frames"]
    liq = shot["liq"]
    visc = bl.LIQUIDS[liq][2]
    res = 120 if quality == "final" else 80
    dom = bl.fluid_domain((3.6, 2.4, 2.2), (0, 0, 1.08), frames, res=res, viscosity=visc, open_borders=False)
    bl.assign(dom, bl.liquid_material(liq))
    obs_hex = "#c9a27a" if ob_is_cube_wood(P) else ("#f4f4f6" if not pal.get("dark") else "#3a3b44")
    if liq == "lava":
        obs_m = bl.burn_material("obs", obs_hex, start=16)
    elif P["obstacle"] == "cube" and "lava" in P["liquids"]:
        obs_m = bl.material("obs", obs_hex, "plastic", rough=.45)
    else:
        obs_m = bl.textured("obs", "concrete") if pal.get("metal") else bl.material("obs", obs_hex, "plastic", rough=.35)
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
    # shallow dish catches every liquid, so no puddle ever runs to the domain walls
    bpy.ops.mesh.primitive_cylinder_add(radius=0.86, depth=0.08, vertices=96, location=(0, 0, -0.02))
    dish = bpy.context.active_object
    bpy.ops.mesh.primitive_torus_add(major_radius=0.84, minor_radius=0.075, major_segments=96, minor_segments=16,
                                     location=(0, 0, 0.07))
    rim = bpy.context.active_object
    dish_m = bl.material("dish", "#2c2d33" if not pal.get("dark") else "#e9e9ee", "ceramic")
    for o in (dish, rim):
        bl.assign(o, dish_m)
        bl.smooth(o)
        bl.fluid_effector(o)
    floor = bl.box("fl", (3.6, 2.4, 0.05), (0, 0, -0.02))
    floor.hide_render = True
    bl.assign(floor, obs_m)
    bl.fluid_effector(floor)
    # The liquid mesh always keeps ~1 grid cell of film against a collider. So each visible
    # obstacle gets a hidden collider one cell smaller (bottom kept on the dish): the film then
    # sits inside the visible surface instead of wrapping it like a gel coat.
    cell = 3.6 / res
    for o in obs:
        bl.assign(o, obs_m)
        bl.smooth(o)
        bpy.context.view_layer.update()
        dx, dy, dz = o.dimensions
        c = o.copy()
        c.data = o.data.copy()
        bpy.context.scene.collection.objects.link(c)
        c.name = o.name + "_col"
        bottom = o.location.z - dz / 2
        c.scale = (o.scale.x * max(0.3, (dx - 2 * cell) / dx), o.scale.y * max(0.3, (dy - 2 * cell) / dy),
                   o.scale.z * max(0.3, (dz - cell) / dz))
        c.location.z = bottom + (o.location.z - bottom) * max(0.3, (dz - cell) / dz)
        c.hide_render = True
        bl.fluid_effector(c)
    if liq == "lava":
        bl.embers(obs[0], 18, frames - 10)
        bl.dim_studio(0.12)
    v = P["vol"] * (0.8 if liq in ("water", "mercury") else 1.0)     # thin liquids spread widest
    src = bl.box("src", (v, v, v * 1.4), (-0.1 if ob != "steps" else -0.45, 0, 1.45))
    bl.fluid_flow(src, "GEOMETRY")
    kit.cam((0.2, -4.0, 1.25), (0, 0, 0.55), lens=44)
    snd = {"lava": "thud", "mercury": "metal"}.get(liq, "squish")
    if liq == "lava":
        import random
        rr = random.Random(shot["i"] * 7 + 1)
        crackle = [{"t": 0.6 + rr.random() * 2.4, "kind": "crack", "intensity": 0.15 + rr.random() * 0.2} for _ in range(14)]
        return {"track": [], "events": [{"t": 0.45, "kind": "thud", "intensity": 0.6}, {"t": 0.5, "kind": "pour", "intensity": 0.5}] + crackle}
    ev = [{"t": 0.42, "kind": "splash", "intensity": 0.8}, {"t": 0.75, "kind": "splash", "intensity": 0.35},
          {"t": 1.2, "kind": "splash", "intensity": 0.2}] if snd == "squish" else [{"t": 0.42, "kind": snd, "intensity": 0.7}]
    return {"track": [], "events": ev}
