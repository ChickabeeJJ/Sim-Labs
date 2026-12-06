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
    from simlab.three_d import bl, kit
    pal = kit.setup(P, shot, quality)
    frames = shot["frames"]
    bl.rb_world(frames, substeps=16, iterations=10)
    kit.floor_col()
    n_st = P["steps"]
    sw, sh = 0.28, 0.16
    steps = kit.stairs(n=n_st, step_w=sw, step_h=sh, width=0.9)
    sm = bl.textured("st", "concrete") if pal.get("metal") else bl.material("st", pal["bg"], "plastic", rough=.45)
    for s in steps:
        bl.assign(s, sm)
        bl.rb_add(s, "PASSIVE", "BOX", friction=.4, bounce=.4)
    top = n_st * sh
    n = shot["n"]
    r = P["r"] if n > 1 else 0.09
    proto = kit.sphere(r, (0, 0, -9), "b", seg=16)
    bl.assign(proto, bl.material("b", "#ffffff", P["material"], use_object_color=True))
    bl.rb_add(proto, "ACTIVE", "SPHERE", mass=0.05, friction=.3, bounce=.45, margin=0.0005)
    side = max(1, int(0.7 / (2.1 * r)))
    cols = pal["cols"]
    balls = []
    for k in range(n):
        layer, idx = divmod(k, side * side)
        i, j = divmod(idx, side)
        loc = (-0.1 + (i - (side - 1) / 2) * 2.1 * r * 0.5, (j - (side - 1) / 2) * 2.1 * r, top + 0.25 + layer * 2.1 * r + (i % 2) * 0.01)
        o = proto if not balls else bl.rb_clone(proto, f"b{k}", loc)
        if o is proto:
            o.location = loc
        f = k / max(1, n - 1) * (len(cols) - 1)
        o.color = bl.hex_rgba(cols[int(f)])
        balls.append(o)
    kit.frame(-0.5, n_st * sw + 0.6, 0.0, top + 0.5, lens=38, side=0.12)
    return {"track": balls[:100], "sound": "glass", "threshold": 0.7, "max_per_frame": 10, "impact_gain": 0.45, "events": []}
