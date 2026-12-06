"""A ball rolls off a ramp into towers of 3 vs 30 levels of blocks."""
NAME = "tower_hit"
STAGE_FRAMES = 110


def sample_params(rng):
    from simlab.three_d import kit
    sets = [[3, 6, 12, 20, 30], [2, 5, 10, 18, 28], [4, 8, 14, 22, 32]]
    return {"levels": sets[int(rng.integers(len(sets)))], "pal": kit.pal_param(rng),
            "style": str(rng.choice(["jenga", "column", "pyramid"])), "ball": str(rng.choice(["chrome", "gold", "glossy"]))}


def plan(P):
    return [{"frames": STAGE_FRAMES, "label": f"{n} levels", "sub": "", "n": n, "i": i} for i, n in enumerate(P["levels"])]


def facts(P):
    return {"stages": [s["label"] for s in plan(P)], "topic": f"{P['style']} tower"}


def build(P, shot, quality):
    from simlab.three_d import bl, kit
    pal = kit.setup(P, shot, quality)
    bl.rb_world(shot["frames"], substeps=20, iterations=16)
    kit.floor_col()
    n = shot["n"]
    L, Wd, H = 0.45, 0.15, 0.09
    blocks = []
    cols = pal["cols"]
    proto = bl.box("blk", (L, Wd * 0.98, H * 0.98), (0, 0, -9), bevel=0.004)
    bl.assign(proto, bl.material("blk", "#ffffff", "plastic", use_object_color=True))
    bl.rb_add(proto, "ACTIVE", "BOX", mass=0.3, friction=.6, bounce=.02, margin=0.0005)
    x0 = 0.55
    for lev in range(n):
        z = H / 2 + lev * H
        if P["style"] == "jenga":
            items = [((x0 + (k - 1) * Wd, 0, z), (0, 0, 1.5708)) if lev % 2 else ((x0, (k - 1) * Wd, z), (0, 0, 0)) for k in range(3)]
        elif P["style"] == "column":
            items = [((x0, (k - 0.5) * Wd, z), (0, 0, 0)) for k in range(2)]
        else:
            m = max(1, 4 - lev // 3)
            items = [((x0, (k - (m - 1) / 2) * Wd, z), (0, 0, 0)) for k in range(m)]
        for loc, rot in items:
            o = proto if not blocks else bl.rb_clone(proto, f"t{len(blocks)}", loc, rot)
            if o is proto:
                o.location, o.rotation_euler = loc, rot
            o.color = bl.hex_rgba(cols[int(lev / max(1, n - 1) * (len(cols) - 1))])
            blocks.append(o)
    rp, (xt, zt), _ = kit.ramp(width=0.6, height=1.0, length=1.2, x0=-0.2)
    bl.assign(rp, bl.material("rp", pal["bg"], "plastic", rough=.4))
    bl.rb_add(rp, "PASSIVE", "MESH", friction=.3)
    ball = kit.sphere(0.13, (xt + 0.07, 0, zt + 0.15))
    bl.assign(ball, bl.textured("ball", P["ball"]) if P["ball"] != "glossy" else kit.mat_for(pal, shot["i"], "glossy", "ball"))
    bl.rb_add(ball, "ACTIVE", "SPHERE", mass=8.0, friction=.4, bounce=.1)
    h = n * H
    kit.cam((0.0, -max(3.4, h * 1.6), max(0.9, h * 0.55)), (0.35, 0, max(0.4, h * 0.45)), lens=40)
    return {"track": [ball] + blocks[:80], "sound": "wood", "threshold": 0.9, "max_per_frame": 8, "events": []}
