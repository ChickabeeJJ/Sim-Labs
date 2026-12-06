"""1 vs 1,000 balls tumbling down the same staircase."""
NAME = "stairs_cascade"
STAGE_FRAMES = 110


def sample_params(rng):
    from simlab.three_d import kit
    sets = [[1, 10, 100, 400, 1000], [1, 25, 150, 500, 900], [1, 5, 50, 250, 800]]
    return {"counts": sets[int(rng.integers(len(sets)))], "pal": kit.pal_param(rng), "steps": int(rng.integers(6, 10)),
            "material": str(rng.choice(["glossy", "metal", "ceramic"])), "r": float(rng.uniform(0.03, 0.045))}


def plan(P):
    return [{"frames": STAGE_FRAMES, "label": f"{n:,} ball{'s' if n > 1 else ''}", "sub": "", "n": n, "i": i}
            for i, n in enumerate(P["counts"])]


def facts(P):
    return {"stages": [s["label"] for s in plan(P)], "topic": "stairs"}


def build(P, shot, quality):
    import math
    from simlab.three_d import bl, kit
    pal = kit.setup(P, shot, quality)
    frames = shot["frames"]
    bl.rb_world(frames, substeps=16, iterations=10)
    kit.floor_col()
    n_st = P["steps"]
    sw, sh, wid = 0.28, 0.16, 0.9
    steps = kit.stairs(n=n_st, step_w=sw, step_h=sh, width=wid)
    sm = bl.textured("st", "concrete") if not pal.get("dark") else bl.material("st", "#3a3c46", "plastic", rough=.5)
    for s in steps:
        bl.assign(s, sm)
        bl.rb_add(s, "PASSIVE", "BOX", friction=.4, bounce=.4)
    top = n_st * sh
    # feed chute: a tilted board that ends at the top step, so the balls arrive rolling
    ang = math.radians(22)
    Lc = 1.3
    x_lo = -sw / 2 + 0.02
    cx, cz = x_lo - Lc / 2 * math.cos(ang), top + Lc / 2 * math.sin(ang) - 0.02
    chute = bl.box("chute", (Lc, wid, 0.04), (cx, 0, cz), bevel=0.005)
    chute.rotation_euler = (0, ang, 0)
    cm = kit.mat_for(pal, 5, "plastic", "chute")
    bl.assign(chute, cm)
    bl.rb_add(chute, "PASSIVE", "BOX", friction=.2, bounce=.2)
    x_hi = x_lo - Lc * math.cos(ang)
    z_hi = top + Lc * math.sin(ang)
    back = bl.box("back", (0.04, wid, 1.4), (x_hi - 0.02, 0, z_hi + 0.5))
    bl.assign(back, cm)
    bl.rb_add(back, "PASSIVE", "BOX")
    n = shot["n"]
    r = P["r"] if n > 1 else 0.08
    proto = kit.sphere(r, (0, 0, -9), "b", seg=16)
    bl.assign(proto, bl.material("b", "#ffffff", P["material"], use_object_color=True))
    bl.rb_add(proto, "ACTIVE", "SPHERE", mass=0.05, friction=.3, bounce=.45, margin=0.0005)
    d = 2.1 * r
    span_x = Lc * math.cos(ang) * 0.8
    nx = max(1, int(span_x / d))
    ny = max(1, int((wid - 0.1) / d))
    cols = pal["cols"]
    balls = []
    for k in range(n):
        layer, idx = divmod(k, nx * ny)
        i, j = divmod(idx, ny)
        x = x_hi + 0.08 + r + i * d if n > 1 else x_hi + 0.15
        y = (j - (ny - 1) / 2) * d if n > 1 else 0.0
        zs = top + (x_lo - x) * math.tan(ang)          # chute surface height under x
        loc = (x, y, zs + 0.06 + r + layer * d + (0.004 if (i + j) % 2 else 0))
        o = proto if not balls else bl.rb_clone(proto, f"b{k}", loc)
        if o is proto:
            o.location = loc
        f = k / max(1, n - 1) * (len(cols) - 1)
        ca, cb = bl.hex_rgba(cols[int(f)]), bl.hex_rgba(cols[min(int(f) + 1, len(cols) - 1)])
        t = f - int(f)
        o.color = tuple(ca[q] * (1 - t) + cb[q] * t for q in range(3)) + (1,)
        balls.append(o)
    layers = math.ceil(n / (nx * ny))
    kit.frame(x_hi - 0.1, n_st * sw + 0.9, 0.0, z_hi + 0.25 + layers * d, lens=38, side=0.12)
    return {"track": balls[:100], "sound": "glass", "threshold": 0.7, "max_per_frame": 10, "impact_gain": 0.45, "events": []}
