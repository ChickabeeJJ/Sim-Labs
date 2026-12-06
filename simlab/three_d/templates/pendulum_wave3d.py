"""3D pendulum wave: 12-24 chrome balls whose lengths are tuned so the swing pattern
snakes, scatters and realigns. Exact pendulum periods; each ball chimes at the bottom."""
NAME = "pendulum_wave3d"
DIRECT = True


def sample_params(rng):
    from simlab.three_d import kit
    return {"n": int(rng.integers(12, 25)), "cycle": float(rng.choice([16.0, 18.0, 20.0])), "k0": int(rng.integers(14, 22)),
            "amp": float(rng.uniform(0.3, 0.45)), "pal": kit.pal_param(rng), "ball": str(rng.choice(["chrome", "gold", "glossy"])),
            "view": str(rng.choice(["end", "angle", "high"]))}


def plan(P):
    return [{"frames": int(P["cycle"] * 30) + 30, "label": f"{P['n']} pendulums", "sub": "", "single": True}]


def facts(P):
    return {"stages": [s["label"] for s in plan(P)], "topic": "pendulum wave"}


def build(P, shot, quality):
    import math
    import bpy
    from simlab.common.music import scale_freq
    from simlab.three_d import bl, kit
    pal = kit.setup(P, shot, quality)
    frames = shot["frames"]
    n = P["n"]
    T = [P["cycle"] / (P["k0"] + i) for i in range(n)]
    Ls = [9.81 * (t / (2 * math.pi)) ** 2 for t in T]
    sc = 1.3 / max(Ls)
    top = 1.75
    span = 2.2
    fm = bl.textured("fr", "chrome")
    beam = bl.box("beam", (0.04, span + 0.1, 0.04), (0, 0, top))
    bl.assign(beam, fm)
    wire_m = bl.material("wire", "#d0d0d4", "metal", rough=.3)
    events = []
    for i in range(n):
        y = (i - (n - 1) / 2) * span / n
        L = Ls[i] * sc
        bpy.ops.object.empty_add(location=(0, y, top))
        e = bpy.context.active_object
        b = kit.sphere(0.045, (0, 0, 0), f"b{i}", seg=24)
        b.parent = e
        b.location = (0, 0, -L)
        bl.assign(b, bl.textured(f"b{i}", P["ball"]) if P["ball"] != "glossy" else kit.mat_for(pal, i, "glossy", "b"))
        bpy.ops.mesh.primitive_cylinder_add(radius=0.002, depth=1, vertices=8)
        s = bpy.context.active_object
        bl.assign(s, wire_m)
        s.scale = (1, 1, L)
        s.parent = e
        s.location = (0, 0, -L / 2)
        w = 2 * math.pi / T[i]
        for f in range(1, frames + 1):
            t = (f - 1) / 30
            e.rotation_euler = (0, P["amp"] * math.cos(w * t), 0)
            e.keyframe_insert("rotation_euler", frame=f)
        m = 0
        while True:
            tc = (math.pi / 2 + m * math.pi) / w
            if tc * 30 > frames:
                break
            events.append({"t": tc, "kind": "note", "timbre": "bell", "intensity": .4, "gain": .5,
                           "pitch": scale_freq(i, 196.0, "pentatonic"), "pan": (i / (n - 1) - .5)})
            m += 1
    cam = {"end": ((0.25, -3.9, 1.5), (0, 0, 1.0)), "angle": ((-2.4, -2.8, 1.5), (0, 0, 1.0)), "high": ((-1.6, -2.4, 3.0), (0, 0, 0.9))}[P["view"]]
    kit.cam(cam[0], cam[1], lens=40)
    return {"track": [], "events": events}
