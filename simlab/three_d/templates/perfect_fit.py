"""Perfect fit: wooden (or stone/plastic) pieces drop one by one into a slot in a board until
the hole is gone and the surface is perfectly flush. Short (7-10 s), clacky, loops well.
Keyframed motion (gravity-eased fall, small landing settle), no physics solver needed."""
NAME = "perfect_fit"
DIRECT = True

GRIDS = [(4, 4), (5, 4), (6, 4), (5, 5), (6, 5)]
LOOKS = ["rosewood", "ash", "walnut", "mixed_wood", "mixed_wood", "pastel"]
MOVES = ["drop", "spin", "slide"]


def sample_params(rng):
    from simlab.three_d import kit
    g = GRIDS[int(rng.integers(len(GRIDS)))]
    return {"gw": g[0], "gh": g[1], "look": str(rng.choice(LOOKS)), "move": str(rng.choice(MOVES)),
            "seed": int(rng.integers(1 << 30)), "pal": kit.pal_param(rng), "cell": float(rng.uniform(0.17, 0.2)),
            "order": str(rng.choice(["random", "rows", "spiral"])), "cam_side": float(rng.uniform(-0.6, 0.6))}


def _pieces(P):
    import random
    from simlab.common.polyomino import partition
    pcs = partition(P["gw"], P["gh"], random.Random(P["seed"]), sizes=(2, 2, 3, 3, 4))
    if P["order"] == "rows":
        pcs.sort(key=lambda p: (min(y for _, y in p), min(x for x, _ in p)))
    elif P["order"] == "spiral":
        cx, cy = (P["gw"] - 1) / 2, (P["gh"] - 1) / 2
        pcs.sort(key=lambda p: -max((x - cx) ** 2 + (y - cy) ** 2 for x, y in p))
    else:
        random.Random(P["seed"] + 1).shuffle(pcs)
    return pcs


def plan(P):
    n = len(_pieces(P))
    gap = 0.55 if n <= 8 else (0.45 if n <= 11 else 0.36)
    frames = int((0.5 + n * gap + 1.4) * 30)
    return [{"frames": frames, "label": "", "sub": "", "single": True, "n": n, "gap": gap}]


def facts(P):
    n = len(_pieces(P))
    names = {"rosewood": "rose-wood", "ash": "ash-wood", "walnut": "walnut", "mixed_wood": "wooden",
             "pastel": "pastel", "marble": "marble"}
    return {"pieces": n, "look": names[P["look"]], "grid": f"{P['gw']}x{P['gh']}", "move": P["move"],
            "stages": [f"{n} pieces"], "topic": "perfect fit"}


def build(P, shot, quality):
    import math
    import random
    from simlab.common.polyomino import outline
    from simlab.three_d import bl, kit
    pal = kit.setup(P, shot, quality, samples=24)
    frames = shot["frames"]
    c = P["cell"]
    gw, gh = P["gw"], P["gh"]
    W, D = gw * c, gh * c
    th = 0.07                                  # piece height = slot depth
    top = 0.16                                 # board top surface
    rim = max(0.22, c * 1.2)
    # board: base plate + four rails around the slot
    stone = P["look"] in ("marble", "pastel")
    board_m = (bl.textured("board", "concrete") if stone else
               (bl.wood_material("board", "#6e4a33", "#4a2f1f", scale=1.6, rough=.5) if P["look"] == "ash"
                else bl.wood_material("board", "#efe6d8", "#cdbb9f", scale=1.6, rough=.5)))
    base = bl.prism("base", [(-W / 2 - rim, -D / 2 - rim), (W / 2 + rim, -D / 2 - rim),
                             (W / 2 + rim, D / 2 + rim), (-W / 2 - rim, D / 2 + rim)], 0.0, top - th, bevel=0.01)
    bl.assign(base, board_m)
    for (x0, y0, x1, y1) in [(-W / 2 - rim, -D / 2 - rim, W / 2 + rim, -D / 2), (-W / 2 - rim, D / 2, W / 2 + rim, D / 2 + rim),
                             (-W / 2 - rim, -D / 2, -W / 2, D / 2), (W / 2, -D / 2, W / 2 + rim, D / 2)]:
        rl = bl.prism("rail", [(x0, y0), (x1, y0), (x1, y1), (x0, y1)], top - th, th, bevel=0.004)
        bl.assign(rl, board_m)
    pcs = _pieces(P)
    n = len(pcs)
    rng = random.Random(P["seed"] + 7)
    woods = {"rosewood": [("#b5654a", "#7a3a2a"), ("#c97a5a", "#8c4a33")], "ash": [("#e2cfa9", "#b89c70"), ("#cfb084", "#a3804f")],
             "walnut": [("#8a5a3b", "#4e3020"), ("#a06c47", "#63402a")],
             "mixed_wood": [("#e2cfa9", "#b89c70"), ("#b5654a", "#7a3a2a"), ("#8a5a3b", "#4e3020"), ("#d39b62", "#9c6634")]}
    cols = pal["cols"]
    events = []
    t0, gap = 0.5, shot["gap"]
    shrink = 0.0025                            # clearance so neighbours never touch visually
    for i, cells in enumerate(pcs):
        poly = outline(cells)
        cxs = sum(x + .5 for x, _ in cells) / len(cells)
        cys = sum(y + .5 for _, y in cells) / len(cells)
        # outline in metres, centred on the piece's own centroid, pulled in by the clearance
        pts = []
        for (x, y) in poly:
            dx, dy = x - cxs, y - cys
            pts.append((dx * c - math.copysign(shrink, dx) if abs(dx) > 1e-9 else 0.0,
                        dy * c - math.copysign(shrink, dy) if abs(dy) > 1e-9 else 0.0))
        o = bl.prism(f"piece{i}", pts, 0.0, th - 0.001, bevel=0.006)
        if P["look"] in woods:
            lt, dk = woods[P["look"]][i % len(woods[P["look"]])]
            m = bl.wood_material(f"pw{i}", lt, dk, scale=2.4, rot=rng.choice([0.0, 1.5708]))
        elif P["look"] == "marble":
            m = bl.textured(f"pm{i}", "marble")
        else:                                   # pastel: linear gradient through the palette
            f = i / max(1, n - 1) * (len(cols) - 1)
            m = bl.material(f"pp{i}", cols[min(int(round(f)), len(cols) - 1)], "plastic", rough=.35)
        bl.assign(o, m)
        X = (cxs - gw / 2) * c
        Y = (cys - gh / 2) * c
        Z = top - th
        tl = t0 + i * gap                       # landing time
        fl = int(round(tl * 30)) + 1
        mv = P["move"]
        if mv == "slide":
            # glide in across the board top from outside, then drop the last few cm into the slot
            side = rng.choice([(-1, 0), (1, 0), (0, -1), (0, 1)])
            far = (W / 2 + rim + 0.5) if side[0] else (D / 2 + rim + 0.5)
            keys = [(fl - 22, (X + side[0] * far, Y + side[1] * far, top + 0.002), 0.0),
                    (fl - 4, (X, Y, top + 0.002), 0.0), (fl, (X, Y, Z), 0.0)]
        else:
            hgt = 0.9
            spin = (math.pi / 2 if mv == "spin" else 0.0) * rng.choice([-1, 1])
            n_fall = int(round(math.sqrt(2 * hgt / 9.81) * 30))
            keys = [(fl - n_fall - 3, (X, Y, Z + hgt), spin)]
            for k in range(1, n_fall + 1):      # free fall: z = h - g t^2 / 2
                tt = k / 30
                frac = min(1.0, (9.81 * tt * tt / 2) / hgt)
                keys.append((fl - n_fall + k, (X, Y, Z + hgt * (1 - frac)), spin * (1 - frac) ** 2))
            keys.append((fl + 2, (X, Y, Z + 0.004), 0.0))   # tiny settle
            keys.append((fl + 4, (X, Y, Z), 0.0))
        o.location = keys[0][1]
        o.rotation_euler = (0, 0, keys[0][2])
        o.keyframe_insert("location", frame=1)
        o.keyframe_insert("rotation_euler", frame=1)
        for fr, loc, rz in keys:
            o.location = loc
            o.rotation_euler = (0, 0, rz)
            o.keyframe_insert("location", frame=max(1, fr))
            o.keyframe_insert("rotation_euler", frame=max(1, fr))
        o.hide_render = True
        o.keyframe_insert("hide_render", frame=1)
        o.hide_render = False
        o.keyframe_insert("hide_render", frame=max(1, keys[0][0]))
        # rising clack per piece; the last one is the satisfying "click"
        last = i == n - 1
        events.append({"t": tl, "kind": "wood", "intensity": 0.9 if last else 0.65, "pitch": 380 + 40 * (i % 8)})
        if last:
            events.append({"t": tl + 0.03, "kind": "tick", "intensity": 0.7, "pitch": 2400.0})
            events.append({"t": tl + 0.1, "kind": "note", "timbre": "bell", "intensity": 0.5, "pitch": 880.0})
    s = P["cam_side"]
    R = max(W, D) + 2 * rim
    kit.cam((s * R * 1.1, -R * 1.25, R * 1.55), (0, 0.02, top - 0.05), lens=40)
    return {"track": [], "events": events}
