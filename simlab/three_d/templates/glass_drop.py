"""Glass balls fall in doubling waves (1, 2, 4, 8, 16) onto a honeycomb floor and shatter (real
particle shards that bounce and slide), each wave in a new tint along a colour gradient; the
finale is one giant gold/chrome ball landing in the middle with a heavy thud that dips the
tiles. Hook: "1, 2, 4, 8, 16... then the GIANT"."""
NAME = "glass_drop"
PATTERNS = ["line", "ring", "spiral", "pairs"]


def sample_params(rng):
    from simlab.three_d import kit
    return {"n": int(rng.integers(4, 8)), "pattern": str(rng.choice(PATTERNS)), "pal": kit.pal_param(rng),
            "floor": str(rng.choice(["honeycomb", "honeycomb", "checker"])), "r": float(rng.uniform(0.2, 0.26)),
            "finale": str(rng.choice(["gold", "chrome"])), "seed": int(rng.integers(1 << 30)),
            "tile_pal": int(rng.integers(0, 6))}


WAVES = [1, 2, 4, 8, 16]


def _waves(P):
    """[(land time, x, y, radius, wave)] for every ball; balls get smaller as waves grow."""
    import math
    import random
    rng = random.Random(P["seed"] + 3)
    out = []
    t = 0.9
    for w, n in enumerate(WAVES):
        r = P["r"] * (0.72 ** w) if w else P["r"]
        spots = []
        tries = 0
        while len(spots) < n and tries < 4000:
            tries += 1
            a, d = rng.uniform(0, 2 * math.pi), 1.45 * math.sqrt(rng.random()) if n > 1 else 0.0
            x, y = d * math.cos(a), d * math.sin(a)
            if all(math.hypot(x - u, y - v) > 2.4 * r for u, v in spots):
                spots.append((x, y))
        for k, (x, y) in enumerate(spots):
            out.append((t + k * (0.9 / max(1, n)), x, y, r, w))
        t += 2.1
    return out


def _times(P):
    wv = _waves(P)
    lands = [b[0] for b in wv]
    finale = max(lands) + 1.6
    return lands, finale


def hud(P, shot, t):
    wv = _waves(P)
    lands, finale = _times(P)
    cur = max([b[4] for b in wv if b[0] - 0.6 <= t] or [0])
    if t >= finale - 0.7:
        return [("1, 2, 4, 8, 16... then the GIANT", 200, 60), ("", 300, 50)]
    n = WAVES[cur]
    return [("1, 2, 4, 8, 16... then the GIANT", 200, 60), (f"Wave {cur + 1}: {n} glass ball{'s' if n > 1 else ''}", 300, 52)]


def plan(P):
    lands, finale = _times(P)
    return [{"frames": int((finale + 2.4) * 30), "label": "", "sub": "", "single": True}]


def facts(P):
    return {"balls": sum(WAVES), "finale": P["finale"], "pattern": "waves", "stages": [f"{n} glass balls" for n in WAVES],
            "topic": "glass balls shatter"}


def _spots(P):
    import math
    n, pat = P["n"], P["pattern"]
    if pat == "line":
        return [((i - (n - 1) / 2) * 0.5, 0.25) for i in range(n)]
    if pat == "ring":
        return [(0.85 * math.cos(2 * math.pi * i / n + .3), 0.85 * math.sin(2 * math.pi * i / n + .3)) for i in range(n)]
    if pat == "spiral":
        return [((0.35 + 0.12 * i) * math.cos(2.3 * i), (0.35 + 0.12 * i) * math.sin(2.3 * i)) for i in range(n)]
    return [((-0.55 if i % 2 == 0 else 0.55), 0.7 - (i // 2) * 0.5) for i in range(n)]


def build(P, shot, quality):
    import math
    import random
    import bpy
    from simlab.three_d import bl, kit
    pal = kit.setup(P, shot, quality, samples=24)
    frames = shot["frames"]
    rng = random.Random(P["seed"])
    lands, finale_t = _times(P)
    tile_cols = kit.PALS[P["tile_pal"] % len(kit.PALS)]["cols"]
    # floor of hexagonal (or square) tiles in a smooth colour gradient
    tiles = []
    hr = 0.16
    if P["floor"] == "honeycomb":
        for q in range(-7, 8):
            for r_ in range(-7, 8):
                x = hr * 1.5 * q
                y = hr * math.sqrt(3) * (r_ + q / 2)
                if x * x + y * y > 1.85 ** 2:
                    continue
                bpy.ops.mesh.primitive_cylinder_add(vertices=6, radius=hr * 0.965, depth=0.06, location=(x, y, 0.03))
                tiles.append(bpy.context.active_object)
    else:
        s = 0.3
        for i in range(-6, 7):
            for j in range(-6, 7):
                x, y = i * s, j * s
                if x * x + y * y > 1.85 ** 2:
                    continue
                tiles.append(bl.box("t", (s * 0.97, s * 0.97, 0.06), (x, y, 0.03), bevel=0.008))
    mats = {}
    for t in tiles:
        d = math.hypot(t.location.x, t.location.y) / 1.85
        k = min(len(tile_cols) - 1, int(d * len(tile_cols)))
        if k not in mats:
            mats[k] = bl.material(f"tile{k}", tile_cols[k], "glossy", rough=.25)
        bl.assign(t, mats[k])
    # invisible collision floor for the shards
    bpy.ops.mesh.primitive_plane_add(size=6, location=(0, 0, 0.0605))
    cf = bpy.context.active_object
    cf.hide_render = True
    cf.modifiers.new("col", "COLLISION")
    cf.collision.damping_factor = 0.55 if hasattr(cf.collision, "damping_factor") else 0
    if hasattr(cf.collision, "friction_factor"):
        cf.collision.friction_factor = 0.6
    events = []
    cols = pal["cols"]
    gms = {}
    for i, (tl, sx, sy, R, w) in enumerate(_waves(P)):
        f = w / (len(WAVES) - 1) * (len(cols) - 1)
        col = cols[min(int(round(f)), len(cols) - 1)]
        if w not in gms:
            gms[w] = bl.glass_material(f"g{w}", tint=col, edge=col, density=2.5)
        gm = gms[w]
        ball = kit.sphere(R, (sx, sy, 3.0), f"ball{i}", seg=40)
        bl.assign(ball, gm)
        fl = int(round(tl * 30)) + 1
        h = 2.2
        nf = int(round(math.sqrt(2 * h / 9.81) * 30))
        ball.hide_render = True
        ball.keyframe_insert("hide_render", frame=1)
        ball.hide_render = False
        ball.keyframe_insert("hide_render", frame=fl - nf - 1)
        for k in range(0, nf + 1):
            tt = k / 30
            z = 0.06 + R + h - min(h, 9.81 * tt * tt / 2)
            ball.location = (sx, sy, z)
            ball.keyframe_insert("location", frame=fl - nf + k)
        bl.burst(ball, fl + 1, (sx, sy, 0.06 + R * 0.9), R * 0.85, gm, count=int(50 + 300 * R),
                 speed=1.5, drop_r=max(0.022, 0.2 * R), shard=True)
        events += bl.burst_events(tl + 1 / 30, n=10 if w < 3 else 3, kind="shatter")
    # finale: a giant metal ball lands in the middle, tiles under it dip
    GR = 0.42
    gold = kit.sphere(GR, (0, 0, 4), "giant", seg=96)
    bl.assign(gold, bl.textured("giant", P["finale"]))
    fl = int(round(finale_t * 30)) + 1
    h = 3.0
    nf = int(round(math.sqrt(2 * h / 9.81) * 30))
    gold.hide_render = True
    gold.keyframe_insert("hide_render", frame=1)
    gold.hide_render = False
    gold.keyframe_insert("hide_render", frame=fl - nf - 1)
    for k in range(0, nf + 1):
        tt = k / 30
        gold.location = (0, 0, 0.06 + GR + h - min(h, 9.81 * tt * tt / 2))
        gold.keyframe_insert("location", frame=fl - nf + k)
    for k, dz in enumerate([-0.03, 0.035, -0.012, 0.01, 0.0]):     # squash-free heavy settle
        gold.location = (0, 0, 0.06 + GR + dz)
        gold.keyframe_insert("location", frame=fl + 1 + 2 * k)
    for t in tiles:
        d = math.hypot(t.location.x, t.location.y)
        if d < GR * 1.2:
            z0 = t.location.z
            t.keyframe_insert("location", frame=fl)
            t.location.z = z0 - 0.025 * (1 - d / (GR * 1.2))
            t.keyframe_insert("location", frame=fl + 2)
            t.location.z = z0
            t.keyframe_insert("location", frame=fl + 9)
    events += [{"t": finale_t, "kind": "thud", "intensity": 1.0, "gain": 1.4},
               {"t": finale_t, "kind": "metal", "intensity": 0.7, "pitch": 140.0},
               {"t": finale_t + 0.06, "kind": "glass", "intensity": 0.4, "gain": 0.5}]
    kit.cam((0.0, -3.2, 2.7), (0, 0.1, 0.35), lens=38)
    return {"track": [], "events": events}
