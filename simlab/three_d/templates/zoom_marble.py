"""Infinite zoom into a corner of polished marble blocks. A cube is cut into eight; seven are
solid marble and the corner one is the same cube again at half the size, forever. The camera
falls into that corner. One loop is three steps (x8) and, when it spins, exactly one full turn,
so the last frame leads straight back into the first and the video loops with no jump. Each level is a slightly different marble tint, drifting as
you fall. Procedural; one period is rendered and played back `repeat` times."""
import math

NAME = "zoom_marble"
DIRECT = True
FPS = 30
K = 2.0                   # zoom per level
STEPS = 3                 # levels per loop (a whole number of turns keeps the lighting identical)
LEVELS = range(-3, 10 + STEPS)    # levels bigger than the frame .. sub-pixel


def sample_params(rng):
    return {"period": float(rng.uniform(2.4, 3.0)), "repeat": 2, "hue0": float(rng.random()),
            "hue_step": float(rng.choice([0.07, 0.1, 0.13])), "tint": float(rng.uniform(0.18, 0.32)),
            "bg": str(rng.choice(["#101116", "#e9e6df", "#16131b"])), "spin": float(rng.choice([0.0, 1.0, 1.0])),
            "look": str(rng.choice(["white", "white", "dark"])), "gap": float(rng.uniform(0.012, 0.02))}


def plan(P):
    n = int(round(P["period"] * STEPS * FPS))
    return [{"frames": n, "label": "", "sub": "", "single": True, "repeat": P["repeat"]}]


def hud(P, shot, t):
    return []                         # loop videos carry no on-screen text


def facts(P):
    return {"topic": "infinite zoom", "loops": P["repeat"], "seconds": round(P["period"] * STEPS * P["repeat"], 1),
            "shape": "marble blocks"}


def build(P, shot, quality):
    import colorsys
    import bpy
    from simlab.three_d import bl
    F = shot["frames"]
    bl.reset(frames=F, samples=28, quality=quality)
    bl.studio(P["bg"], light="soft", world_strength=0.9)
    for o in list(bpy.context.scene.objects):
        if o.type == "MESH":
            o.hide_render = True
    if P["look"] == "dark":
        mat = bl.stone_material("marble", base="#2b2c31", vein="#d8d4cc", kind="marble", scale=0.8, rough=0.12,
                                tint_by_object=True, vein_width=0.014, detail=2.5, distortion=0.25)
    else:
        mat = bl.stone_material("marble", base="#f4f2ed", vein="#77736d", kind="marble", scale=0.8, rough=0.12,
                                tint_by_object=True, vein_width=0.014, detail=2.5, distortion=0.25)
    # one level: the seven non-corner octants of the unit cube (corner at the origin, the cube
    # hangs below it so the camera looks down into the corner)
    g = P["gap"]
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0, 0, 0))
    unit = bpy.context.active_object
    unit.scale = (0.5 - g, 0.5 - g, 0.5 - g)
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    bv = unit.modifiers.new("bev", "BEVEL")
    bv.width = 0.02
    bv.segments = 3
    bl.assign(unit, mat)
    root = bpy.data.objects.new("root", None)
    bpy.context.scene.collection.objects.link(root)
    lv_objs = []
    for n in LEVELS:
        s = K ** (-n)
        group = []
        for i in range(2):
            for j in range(2):
                for k in range(2):
                    if (i, j, k) == (0, 0, 0):
                        continue
                    o = unit.copy()
                    bpy.context.scene.collection.objects.link(o)
                    o.location = ((i + 0.5) * 0.5 * s, (j + 0.5) * 0.5 * s, -(k + 0.5) * 0.5 * s)
                    o.scale = (s, s, s)
                    # each octant turned its own way (the same at every level) so the veins vary
                    o.rotation_euler = (math.pi / 2 * ((i + 2 * j) % 4), math.pi / 2 * ((j + k) % 4), math.pi / 2 * (i + k))
                    o.parent = root
                    group.append(o)
        lv_objs.append((n, group))
    unit.hide_render = True
    unit.hide_viewport = True

    def col(m):
        h = (P["hue0"] + P["hue_step"] * m) % 1.0
        r, gg, b = colorsys.hsv_to_rgb(h, P["tint"], 1.0)
        return (r ** 2.2, gg ** 2.2, b ** 2.2, 1.0)

    axis = (1 / 3 ** .5, 1 / 3 ** .5, -1 / 3 ** .5)

    def apply(scene, *a):
        f = scene.frame_current + scene.frame_subframe - 1
        u = f / F                         # no wrap, so motion blur stays smooth at the loop point
        z = K ** (STEPS * u)
        root.scale = (z, z, z)
        root.rotation_mode = "AXIS_ANGLE"
        # one full turn per loop, so the blocks, veins and lighting all match at the loop point
        root.rotation_axis_angle = (P["spin"] * 2 * math.pi * u, *axis)
        for n, group in lv_objs:
            c = col(n - STEPS * u)
            for o in group:
                o.color = c

    bpy.app.handlers.frame_change_pre.clear()
    bpy.app.handlers.frame_change_pre.append(apply)
    apply(bpy.context.scene)
    lights = [o for o in bpy.context.scene.objects if o.type == "LIGHT"]
    for o, pos in zip(lights, [(-3.0, -1.2, 2.6), (-1.0, -3.2, 1.8), (-2.4, -2.4, 3.4), (-3.2, -3.0, 0.6)]):
        o.location = pos
        o.data.energy *= 0.6 if P["look"] == "white" else 0.9
        bl.look_at(o, (0, 0, 0))
    cam = bl.camera((-0.62, -0.62, 0.5), (0.03, 0.03, -0.04), lens=28)
    cam.data.clip_start = 0.0005
    events = [{"t": 0.0, "kind": "whoosh", "intensity": 0.3}]
    for q in range(3 * STEPS):
        events.append({"t": P["period"] * q / 3, "kind": "note", "timbre": "soft", "intensity": 0.3,
                       "pitch": [261.63, 329.63, 392.0][q % 3]})
    return {"track": [], "events": events}
