"""Friction 0% to 100%: the same block released on the same slope."""
NAME = "friction_ramp"
STAGE_FRAMES = 90


def sample_params(rng):
    from simlab.three_d import kit
    sets = [[0, 25, 50, 75, 100], [0, 10, 30, 60, 100], [0, 20, 40, 60, 80, 100]]
    return {"levels": sets[int(rng.integers(len(sets)))], "pal": kit.pal_param(rng),
            "angle": float(rng.uniform(26, 38)), "shape": str(rng.choice(["cube", "puck", "brick"]))}


def plan(P):
    return [{"frames": STAGE_FRAMES, "label": f"{lv}% friction", "sub": "", "level": lv, "i": i} for i, lv in enumerate(P["levels"])]


def facts(P):
    return {"stages": [s["label"] for s in plan(P)], "topic": "friction"}


def build(P, shot, quality):
    import math
    import bpy
    from simlab.three_d import bl, kit
    pal = kit.setup(P, shot, quality)
    bl.rb_world(shot["frames"], substeps=20)
    kit.floor_col(friction=0.5)
    a = math.radians(P["angle"])
    L = 1.8
    slope = bl.box("slope", (L, 0.7, 0.08), (0, 0, 0), bevel=0.005)
    slope.rotation_euler = (0, a, 0)
    slope.location = (0, 0, L / 2 * math.sin(a) + 0.04)
    bl.assign(slope, bl.textured("sl", "concrete") if pal.get("metal") else kit.mat_for(pal, 5, "plastic", "sl"))
    mu = shot["level"] / 100
    bl.rb_add(slope, "PASSIVE", "BOX", friction=max(mu, 0.0))
    dims = {"cube": (0.3, 0.3, 0.3), "puck": (0.34, 0.34, 0.12), "brick": (0.4, 0.22, 0.16)}[P["shape"]]
    blk = bl.box("blk", dims, (0, 0, 0), bevel=0.01)
    blk.rotation_euler = (0, a, 0)
    d = L / 2 - 0.25
    blk.location = (-d * math.cos(a) + math.sin(a) * (dims[2] / 2 + 0.045), 0, slope.location.z + d * math.sin(a) + math.cos(a) * (dims[2] / 2 + 0.045))
    bl.assign(blk, kit.mat_for(pal, shot["i"], "glossy", "blk"))
    bl.rb_add(blk, "ACTIVE", "BOX", mass=1.0, friction=mu, bounce=0.05)
    kit.frame(-0.95, 1.5, 0.0, L * math.sin(a) + 0.35, lens=40, side=0.06)
    return {"track": [blk], "sound": "wood", "threshold": 1.0, "events": []}
