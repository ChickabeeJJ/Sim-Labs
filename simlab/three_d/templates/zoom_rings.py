"""Infinite zoom: glossy rings nested inside each other like a gyroscope, each one smaller by the
same ratio and turning on its own axis. The camera falls through the middle forever; after one
step every ring has taken the place (size, tilt, spin and colour) of the one outside it, so the
video loops perfectly several times. Procedural, no physics; one period is rendered and played
back `repeat` times."""
import math

NAME = "zoom_rings"
DIRECT = True
FPS = 30
N_OUT, N_IN = 3, 17        # rings bigger than the frame / rings inside it


def sample_params(rng):
    return {"period": float(rng.uniform(2.6, 3.4)), "repeat": int(rng.choice([4, 5])), "ratio": float(rng.uniform(1.32, 1.45)),
            "tilt": float(rng.uniform(0.25, 0.45)), "twist": float(rng.uniform(0.6, 1.2)), "hue0": float(rng.random()),
            "hue_step": float(rng.choice([0.07, 0.1, 0.14])), "bg": str(rng.choice(["#0b0c12", "#121018", "#0b0c12", "#1a1d24"])),
            "look": str(rng.choice(["metal", "glossy", "glossy"]))}


def plan(P):
    n = int(round(P["period"] * FPS))
    return [{"frames": n, "label": "", "sub": "", "single": True, "repeat": P["repeat"]}]


def hud(P, shot, t):
    return []                         # loop videos carry no on-screen text


def facts(P):
    return {"topic": "infinite zoom", "loops": P["repeat"], "seconds": round(P["period"] * P["repeat"], 1),
            "shape": "nested rings"}


def build(P, shot, quality):
    import colorsys
    import bpy
    from mathutils import Euler
    from simlab.three_d import bl
    F = shot["frames"]
    bl.reset(frames=F, samples=24, quality=quality)
    bl.studio(P["bg"], light="dramatic", world_strength=0.5)
    for o in list(bpy.context.scene.objects):
        if o.type == "MESH":
            o.hide_render = True
    q = P["ratio"]
    R0 = 1.0
    mat = bl.material("ring", "#ffffff", "glossy", use_object_color=True) if P["look"] != "metal" else None
    rings = []
    idx = list(range(-N_OUT, N_IN))
    for n in idx:
        bpy.ops.mesh.primitive_torus_add(major_radius=1.0, minor_radius=0.045, major_segments=160, minor_segments=32,
                                         location=(0, 0, 0))
        o = bpy.context.active_object
        o.name = f"ring{n}"
        bl.smooth(o)
        if mat is not None:
            bl.assign(o, mat)
        else:
            bl.assign(o, bl.material(f"rm{n}", "#ffffff", "metal", rough=0.18, use_object_color=True))
        o.rotation_mode = "XYZ"
        rings.append((n, o))
    def col(m):
        h = (P["hue0"] + P["hue_step"] * m) % 1.0
        r, g, b = colorsys.hsv_to_rgb(h, 0.75, 1.0)
        return (r ** 2.2, g ** 2.2, b ** 2.2, 1.0)

    def apply(scene, *a):
        f = scene.frame_current + scene.frame_subframe - 1
        u = f / F
        for n, o in rings:
            m = n - u                                   # continuous ring index: one step per period
            s = R0 * q ** (-m)
            o.scale = (s, s, s * 1.0)
            # tilt alternates in a rotating pattern that depends only on m: ring n at u=1 == ring n-1 at u=0
            # rings face the camera (axis along y), each tipped a little in a pattern set by m
            o.rotation_euler = Euler((math.pi / 2 + P["tilt"] * math.sin(m * P["twist"]),
                                      P["tilt"] * math.cos(m * P["twist"]), 0.0), "XYZ")
            o.color = col(m)

    bpy.app.handlers.frame_change_pre.clear()
    bpy.app.handlers.frame_change_pre.append(apply)
    apply(bpy.context.scene)
    # camera on the axis, looking into the middle; the zoom comes from the rings growing
    cam = bl.camera((0.0, -4.2, 0.0), (0, 0, 0), lens=32)
    cam.data.clip_start = 0.001
    events = [{"t": 0.0, "kind": "whoosh", "intensity": 0.3}]
    for k in range(3):
        events.append({"t": P["period"] * k / 3, "kind": "note", "timbre": "bell", "intensity": 0.28,
                       "pitch": [523.25, 659.25, 783.99][k]})
    return {"track": [], "events": events}
