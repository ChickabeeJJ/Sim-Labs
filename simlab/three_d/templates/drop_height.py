"""1 m vs 100 m: the same jelly shape dropped from higher and higher. The fall is fully
simulated from the real height (so the impact speed is real, v = sqrt(2 g h)); the video
starts 0.7 s before impact."""
NAME = "drop_height"
STAGE_TAIL = 80
HEIGHTS = [1, 2, 5, 10, 25, 50, 100]


def sample_params(rng):
    from simlab.three_d import kit
    k = int(rng.integers(5, 7))
    hs = sorted(int(x) for x in rng.choice(HEIGHTS[1:], size=k - 1, replace=False))
    return {"heights": [1] + hs, "pal": kit.pal_param(rng), "shape": str(rng.choice(["cube", "sphere", "capsule", "cylinder"])),
            "material": str(rng.choice(["jelly", "glossy"]))}


def _lead(h):
    import math
    t_land = math.sqrt(2 * h / 9.81)
    return max(0, int((t_land - 0.7) * 30))


def plan(P):
    out = []
    for i, h in enumerate(P["heights"]):
        skip = _lead(h)
        out.append({"frames": skip + STAGE_TAIL, "skip": skip, "label": f"{h} m drop",
                    "sub": f"{(2 * 9.81 * h) ** 0.5 * 3.6:.0f} km/h at impact", "h": h, "i": i})
    return out


def facts(P):
    return {"stages": [s["label"] for s in plan(P)], "topic": "drop height"}


def build(P, shot, quality):
    import math
    from simlab.three_d import bl, kit
    pal = kit.setup(P, shot, quality)
    frames = shot["frames"]
    h = shot["h"]
    kit.floor_col(collision=True)
    v = math.sqrt(2 * 9.81 * h)
    o = bl.soft_shape(P["shape"], 0.5, (0, 0, 0.27 + h))
    o.rotation_euler = (0.1, 0.15, 0.2)
    bl.assign(o, bl.material("j", kit.stage_color(pal, shot["i"]), P["material"]))
    cl = o.modifiers.new("cloth", "CLOTH")
    s = cl.settings
    s.quality = int(min(45, 12 + v * 0.9))       # more sub-steps for faster impacts
    s.mass = 0.05
    s.tension_stiffness = 12
    s.compression_stiffness = 12
    s.bending_stiffness = 0.6
    s.use_pressure = True
    s.uniform_pressure_force = 5
    s.air_damping = 0.0
    cl.collision_settings.distance_min = 0.012
    cl.collision_settings.collision_quality = 5
    cl.point_cache.frame_end = frames
    sub = o.modifiers.new("sm", "SUBSURF"); sub.levels = 1; sub.render_levels = 1
    kit.cam((0.2, -3.4, 1.0), (0, 0, 0.45), lens=44)
    t_land = math.sqrt(2 * h / 9.81)
    return {"track": [o], "sound": "squish", "deform": True, "threshold": 1.5,
            "events": [{"t": t_land, "kind": "thud", "intensity": min(1, 0.3 + v / 40), "gain": 0.7}]}
