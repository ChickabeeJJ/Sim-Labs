"""Same drop on the Moon, Mars, Earth, Jupiter and the Sun: a bouncy ball lands on a
pyramid of blocks under each world's real surface gravity."""
NAME = "gravity_planets"
STAGE_FRAMES = 96
WORLDS = [("Pluto", 0.62), ("Moon", 1.62), ("Mars", 3.71), ("Earth", 9.81), ("Saturn", 10.44),
          ("Jupiter", 24.79), ("Sun", 274.0)]


def sample_params(rng):
    from simlab.three_d import kit
    k = int(rng.integers(0, 2))
    picks = [WORLDS[i] for i in sorted(rng.choice(range(1, 7), size=4, replace=False))]
    worlds = [WORLDS[0] if k else WORLDS[1]] + [w for w in picks if w[0] not in ("Pluto", "Moon")]
    while len(worlds) < 5:
        worlds.append(("Earth", 9.81))
    worlds = sorted({w[0]: w for w in worlds}.values(), key=lambda w: w[1])
    if worlds[-1][0] != "Sun":
        worlds.append(WORLDS[-1])
    return {"worlds": [list(w) for w in worlds], "pal": kit.pal_param(rng), "rows": int(rng.integers(3, 6)),
            "drop": float(rng.uniform(1.6, 2.4)), "ball_r": float(rng.uniform(0.12, 0.2)), "bounce": float(rng.uniform(0.6, 0.85))}


def plan(P):
    return [{"frames": STAGE_FRAMES, "label": w[0], "sub": f"{w[1]:g} m/s²", "g": w[1], "i": i} for i, w in enumerate(P["worlds"])]


def facts(P):
    return {"stages": [s["label"] for s in plan(P)], "topic": "gravity"}


def build(P, shot, quality):
    import bpy
    from simlab.three_d import bl, kit
    pal = kit.setup(P, shot, quality)
    bpy.context.scene.gravity = (0, 0, -shot["g"])
    bl.rb_world(shot["frames"], substeps=40 if shot["g"] > 50 else 20)
    kit.floor_col()
    s = 0.16
    blocks = []
    mat = kit.mat_for(pal, shot["i"] + 1, "plastic", "blk")
    rows = P["rows"]
    proto = bl.box("blk", (s, s, s), (0, 0, -9), bevel=0.006)
    bl.assign(proto, mat)
    bl.rb_add(proto, "ACTIVE", "BOX", mass=0.12, friction=.5, bounce=.1)
    for r in range(rows):
        n = rows - r
        for i in range(n):
            for j in range(n):
                loc = ((i - (n - 1) / 2) * s * 1.01, (j - (n - 1) / 2) * s * 1.01, s / 2 + r * s)
                o = proto if not blocks else bl.rb_clone(proto, f"b{r}_{i}_{j}", loc)
                if o is proto:
                    o.location = loc
                blocks.append(o)
    ball = kit.sphere(P["ball_r"], (0.05, 0.02, rows * s + P["drop"]))
    bl.assign(ball, kit.mat_for(pal, shot["i"], "glossy", "ball"))
    bl.rb_add(ball, "ACTIVE", "SPHERE", mass=6.0, friction=.5, bounce=P["bounce"])
    kit.frame(-1.0, 1.0, 0.0, rows * s + P["drop"] * 0.6, lens=42, side=0.08)
    return {"track": [ball] + blocks[:60], "sound": "wood", "threshold": 0.8, "max_per_frame": 6, "events": []}
