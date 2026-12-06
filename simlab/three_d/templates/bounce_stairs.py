"""Bounciness 0% to 100%: the same ball rolls off a ramp and down a staircase."""
NAME = "bounce_stairs"
STAGE_FRAMES = 105


def sample_params(rng):
    from simlab.three_d import kit
    sets = [[0, 25, 50, 75, 100], [0, 20, 40, 60, 80, 100], [0, 50, 90, 99, 100]]
    return {"levels": sets[int(rng.integers(len(sets)))], "pal": kit.pal_param(rng), "steps": int(rng.integers(5, 9)),
            "ball_r": float(rng.uniform(0.09, 0.15)), "step_h": float(rng.uniform(0.16, 0.26))}


def plan(P):
    return [{"frames": STAGE_FRAMES, "label": f"{lv}% bounce", "sub": "", "level": lv, "i": i} for i, lv in enumerate(P["levels"])]


def facts(P):
    return {"stages": [s["label"] for s in plan(P)], "topic": "bounciness"}


def build(P, shot, quality):
    from simlab.three_d import bl, kit
    pal = kit.setup(P, shot, quality)
    bl.rb_world(shot["frames"], substeps=30)
    kit.floor_col()
    n, sh = P["steps"], P["step_h"]
    steps = kit.stairs(n=n, step_w=0.34, step_h=sh)
    m = kit.mat_for(pal, 5, "plastic", "st") if not pal.get("metal") else bl.textured("st", "concrete")
    for st in steps:
        bl.assign(st, m)
        bl.rb_add(st, "PASSIVE", "BOX", friction=.5, bounce=1.0)
    top = n * sh
    rp, (x_top, z_top), _ = kit.ramp(width=0.5, height=0.7, length=0.8, x0=-0.17)
    rp.location.z = top
    bl.assign(rp, m)
    bl.rb_add(rp, "PASSIVE", "MESH", friction=.4, bounce=.3)
    lv = shot["level"] / 100
    ball = kit.sphere(P["ball_r"], (x_top + 0.06, 0, top + 0.7 + P["ball_r"] + 0.02))
    bl.assign(ball, kit.mat_for(pal, shot["i"], "glossy", "ball"))
    bl.rb_add(ball, "ACTIVE", "SPHERE", mass=1.0, friction=.4, bounce=lv, damping=(0.0, 0.05))
    span = n * 0.34
    kit.cam((span / 2 + 0.3, -4.6, top * 0.75 + 0.5), (span / 2 - 0.2, 0, top * 0.45), lens=42)
    return {"track": [ball], "sound": "rubber", "threshold": 0.9, "events": []}
