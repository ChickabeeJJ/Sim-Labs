"""A heavy ball dropped into a pit of 10 vs 2,500 small balls."""
NAME = "ball_pit"
STAGE_FRAMES = 100


def sample_params(rng):
    from simlab.three_d import kit
    sets = [[10, 100, 500, 1000, 2500], [1, 50, 250, 1000, 2000], [20, 200, 600, 1200, 2400]]
    return {"counts": sets[int(rng.integers(len(sets)))], "pal": kit.pal_param(rng),
            "big": str(rng.choice(["gold", "chrome", "glossy"])), "drop": float(rng.uniform(1.5, 2.3))}


def plan(P):
    return [{"frames": STAGE_FRAMES, "label": f"{n:,} ball{'s' if n > 1 else ''}", "sub": "", "count": n, "i": i}
            for i, n in enumerate(P["counts"])]


def facts(P):
    return {"stages": [s["label"] for s in plan(P)], "topic": "ball pit"}


def build(P, shot, quality):
    from simlab.three_d import bl, kit
    pal = kit.setup(P, shot, quality)
    bl.rb_world(shot["frames"], substeps=16, iterations=12)
    kit.floor_col()
    W = 1.4
    wall_m = bl.material("pit", pal["bg"], "plastic", rough=.4)
    for (sx, sy, x, y) in ((W, 0.06, 0, -W / 2), (W, 0.06, 0, W / 2), (0.06, W, -W / 2, 0), (0.06, W, W / 2, 0)):
        w = bl.box("wall", (sx, sy, 0.6), (x, y, 0.3), bevel=0.01)
        bl.assign(w, wall_m)
        bl.rb_add(w, "PASSIVE", "BOX")
    n = shot["count"]
    r = 0.045
    proto = kit.sphere(r, (0, 0, -9), "sb", seg=16)
    bl.rb_add(proto, "ACTIVE", "SPHERE", mass=0.02, friction=.3, bounce=.4, margin=0.0005)
    bl.assign(proto, bl.material("sb", "#ffffff", "glossy", use_object_color=True))
    side = int((W - 0.1) / (2 * r))
    balls = []
    cols = pal["cols"]
    for k in range(n):
        layer, idx = divmod(k, side * side)
        i, j = divmod(idx, side)
        loc = ((i - (side - 1) / 2) * 2 * r * 1.01, (j - (side - 1) / 2) * 2 * r * 1.01, r + layer * 2 * r * 1.01)
        o = proto if not balls else bl.rb_clone(proto, f"s{k}", loc)
        if o is proto:
            o.location = loc
        f = layer / max(1, (n - 1) // (side * side)) if n > side * side else i / max(1, side - 1)
        c0 = bl.hex_rgba(cols[int(f * (len(cols) - 1))])
        o.color = c0
        balls.append(o)
    top = r + (n // (side * side)) * 2 * r
    big = kit.sphere(0.24, (0.03, 0.02, top + P["drop"]))
    bl.assign(big, bl.textured("big", P["big"]) if P["big"] != "glossy" else kit.mat_for(pal, shot["i"], "glossy", "big"))
    bl.rb_add(big, "ACTIVE", "SPHERE", mass=40.0, friction=.4, bounce=.2)
    kit.cam((0.3, -3.6, 2.2), (0, 0, 0.35), lens=44)
    return {"track": [big] + balls[:60], "sound": "rubber", "threshold": 0.8, "max_per_frame": 8, "events": []}
