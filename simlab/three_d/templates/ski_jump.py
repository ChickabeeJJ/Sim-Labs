"""Drop height vs jump distance: the same ball rolls down a ski-jump from higher and higher
starts and flies off the kicker. Range grows with launch speed (v ~ sqrt(h))."""
NAME = "ski_jump"
STAGE_FRAMES = 105


def sample_params(rng):
    from simlab.three_d import kit
    sets = [[0.25, 0.5, 0.75, 1.0, 1.25], [0.2, 0.4, 0.6, 0.9, 1.2, 1.5], [0.3, 0.6, 0.9, 1.2, 1.5]]
    return {"heights": sets[int(rng.integers(len(sets)))], "pal": kit.pal_param(rng),
            "kick": float(rng.uniform(22, 35)), "ball": str(rng.choice(["glossy", "chrome", "gold", "marble"]))}


def plan(P):
    return [{"frames": STAGE_FRAMES, "label": f"{h:g} m drop", "sub": "", "h": h, "i": i} for i, h in enumerate(P["heights"])]


def facts(P):
    return {"stages": [s["label"] for s in plan(P)], "topic": "ski jump"}


def build(P, shot, quality):
    import math
    from simlab.three_d import bl, kit
    pal = kit.setup(P, shot, quality, size=80, back_y=16)
    bl.rb_world(shot["frames"], substeps=40, iterations=20)
    kit.floor_col(friction=0.7)
    H = max(P["heights"])                 # same track every stage; only the start point moves
    h0 = 0.12                             # height of the flat run-out
    L = 0.8 * H + 0.4
    prof = []
    for i in range(41):                   # descent: steep at the top, flat at x = 0
        t = i / 40 * math.pi / 2
        prof.append((-L * math.cos(t), h0 + (H + 0.15) * (1 - math.sin(t))))
    R, k = 0.45, math.radians(P["kick"])
    for i in range(1, 13):                # kicker: circular arc rising to the launch angle
        f = k * i / 12
        prof.append((R * math.sin(f), h0 + R * (1 - math.cos(f))))
    tr = kit.track(prof, width=0.5, thick=0.1)
    bl.assign(tr, kit.mat_for(pal, 5, "plastic", "trk"))
    bl.rb_add(tr, "PASSIVE", "MESH", friction=.6, bounce=.05)
    # legs under the kicker lip so the track doesn't float
    xl, zl = prof[-1]
    leg = bl.box("leg", (0.06, 0.4, zl), (xl - 0.05, 0, zl / 2))
    bl.assign(leg, bl.textured("leg", "brushed"))
    # start: the profile point whose height is h above the run-out
    h = shot["h"]
    i0 = min(range(41), key=lambda j: abs(prof[j][1] - (h0 + h)))
    br = 0.09
    ball = kit.sphere(br, kit.on_profile(prof, i0, br), "ball")
    m = kit.mat_for(pal, shot["i"], "glossy", "b") if P["ball"] == "glossy" else bl.textured("b", P["ball"])
    bl.assign(ball, m)
    bl.rb_add(ball, "ACTIVE", "SPHERE", mass=0.5, friction=.6, bounce=.35, damping=(0.0, 0.05))
    # distance markers every 0.5 m beyond the kicker
    mk = bl.material("mk", "#ffffff" if pal.get("dark") else "#2b2b30", "plastic", rough=.5)
    for j in range(1, 9):
        x = xl + 0.5 * j
        s = bl.box(f"mk{j}", (0.015, 0.7, 0.002), (x, 0, 0.001))
        bl.assign(s, mk)
    # side camera that pans to keep the ball in frame (Track To on the baked ball)
    cam = kit.cam((0.2, -3.4, 0.9 + 0.3 * H), (0, 0, 0.4), lens=38)
    c = cam.constraints.new("DAMPED_TRACK")
    c.target = ball
    c.track_axis = "TRACK_NEGATIVE_Z"
    c.influence = 0.85
    return {"track": [ball], "sound": "rubber", "threshold": 0.8, "events": []}
