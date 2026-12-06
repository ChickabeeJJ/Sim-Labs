"""1 vs 300 dominoes: spirals of dominoes toppled by a pusher, more arms each stage.
Real rigid-body chain reaction (the pusher is a kinematic paddle, so the start never fails)."""
import math

NAME = "domino"
FPS = 30
W, D, H = 0.17, 0.035, 0.34          # domino size (m), 2x real scale for a stable sim
GAP = 0.19


def sample_params(rng):
    from simlab.three_d import kit
    sets = [[1, 10, 40, 120, 300], [1, 6, 30, 100, 240], [1, 12, 50, 150, 280]]
    return {"counts": sets[int(rng.integers(len(sets)))], "pal": kit.pal_param(rng),
            "material": str(rng.choice(["glossy", "plastic", "ceramic"])), "twist": float(rng.uniform(0.6, 0.9))}


def _arms(n):
    return 1 if n < 20 else 2 if n < 80 else 3 if n < 200 else 4


def plan(P):
    out = []
    for i, n in enumerate(P["counts"]):
        per = math.ceil(n / _arms(n))
        secs = min(12.0, 2.6 + per * GAP / 1.1)
        out.append({"frames": int(secs * FPS), "label": f"{n:,} domino{'es' if n > 1 else ''}", "sub": "", "n": n, "i": i})
    return out


def facts(P):
    return {"stages": [s["label"] for s in plan(P)], "topic": "domino", "dominoes": P["counts"][-1], "arms": _arms(P["counts"][-1])}


def build(P, shot, quality):
    import bpy
    from simlab.three_d import bl, kit
    pal = kit.setup(P, shot, quality)
    frames = shot["frames"]
    bl.rb_world(frames, substeps=12, iterations=20)
    kit.floor_col(friction=.8)
    n = shot["n"]
    arms = _arms(n)
    per = math.ceil(n / arms)
    mat = bl.material("dom", "#ffffff", P["material"], use_object_color=True)
    proto = bl.box("dom", (W, D, H), (0, 0, -5), bevel=0.006)
    bl.assign(proto, mat)
    bl.rb_add(proto, "ACTIVE", "BOX", mass=0.05, friction=.45, bounce=.05, margin=0.0005)
    cols = pal["cols"]
    objs, starts = [], []
    bspir = 0.38 * arms / (2 * math.pi) * P["twist"] / 0.7
    rmax = 0.5
    k = 0
    for a in range(arms):
        base = 2 * math.pi * a / arms
        phi, r0 = 0.0, 0.45
        for i in range(per):
            if k >= n:
                break
            r = r0 + bspir * phi
            x, y = r * math.cos(phi + base), r * math.sin(phi + base)
            tx = bspir * math.cos(phi + base) - r * math.sin(phi + base)
            ty = bspir * math.sin(phi + base) + r * math.cos(phi + base)
            tl = math.hypot(tx, ty)
            yaw = math.atan2(ty, tx) - math.pi / 2
            o = proto if not objs else bl.rb_clone(proto, f"d{a}_{i}", (x, y, H / 2), (0, 0, yaw))
            if o is proto:
                o.location = (x, y, H / 2)
                o.rotation_euler = (0, 0, yaw)
            f = (i / max(1, per - 1)) * (len(cols) - 1)
            k0, k1 = int(f), min(int(f) + 1, len(cols) - 1)
            ca, cb = bl.hex_rgba(cols[k0]), bl.hex_rgba(cols[k1])
            t = f - k0
            o.color = tuple(ca[q] * (1 - t) + cb[q] * t for q in range(3)) + (1,)
            if i == 0:
                starts.append((x, y, tx / tl, ty / tl, yaw))
            objs.append(o)
            rmax = max(rmax, r)
            k += 1
            phi += GAP / math.sqrt(r * r + bspir * bspir)
    # kinematic paddles tap the first domino of every arm at t = 0.8 s
    for j, (x, y, ux, uy, yaw) in enumerate(starts):
        p = bl.box(f"push{j}", (0.08, 0.04, 0.06), (x - ux * 0.2, y - uy * 0.2, H * 0.85))
        p.rotation_euler = (0, 0, yaw)
        bl.assign(p, bl.textured(f"push{j}", "chrome"))
        bl.rb_add(p, "PASSIVE", "BOX")
        p.rigid_body.kinematic = True
        p.keyframe_insert("location", frame=1)
        p.keyframe_insert("location", frame=22)
        p.location = (x - ux * 0.02, y - uy * 0.02, H * 0.85)
        p.keyframe_insert("location", frame=30)
        p.location = (x - ux * 0.2, y - uy * 0.2, H * 0.85)
        p.keyframe_insert("location", frame=44)
    cd = 4.0 * rmax + 0.7
    kit.cam((0, -cd * 0.62, cd * 0.8), (0, 0.06 * cd, 0), lens=32)
    return {"track": objs[:160], "sound": "wood", "events": [], "threshold": 0.9, "max_per_frame": 8}
