"""Perfect fit: wooden (or stone/plastic) pieces drop one by one into a slot until the hole is
gone and the surface is perfectly flush - three boards in a row, each bigger and faster than the
last, and the very last piece is GOLD. Keyframed motion (gravity-eased fall, small settle)."""
NAME = "perfect_fit"
DIRECT = True

GRIDS = [(6, 5), (6, 6), (7, 5), (7, 6)]
FIRST = [(3, 3), (4, 3)]
MIDDLE = [(4, 4), (5, 4)]
LOOKS = ["rosewood", "ash", "walnut", "mixed_wood", "mixed_wood", "pastel"]
MOVES = ["drop", "spin", "slide"]


def sample_params(rng):
    from simlab.three_d import kit
    g = GRIDS[int(rng.integers(len(GRIDS)))]
    return {"gw": g[0], "gh": g[1], "look": str(rng.choice(LOOKS)), "move": str(rng.choice(MOVES)),
            "seed": int(rng.integers(1 << 30)), "pal": kit.pal_param(rng), "cell": float(rng.uniform(0.17, 0.2)),
            "order": str(rng.choice(["random", "rows", "spiral"])), "cam_side": float(rng.uniform(-0.6, 0.6))}


def boards(P):
    """[(gw, gh, seed)] small -> big."""
    a = FIRST[P["seed"] % len(FIRST)]
    b = MIDDLE[(P["seed"] // 7) % len(MIDDLE)]
    return [(a[0], a[1], P["seed"] + 11), (b[0], b[1], P["seed"] + 22), (P["gw"], P["gh"], P["seed"])]


def _pieces(P, gw=None, gh=None, seed=None):
    import random
    from simlab.common.polyomino import partition
    gw, gh, seed = gw or P["gw"], gh or P["gh"], P["seed"] if seed is None else seed
    P = dict(P, gw=gw, gh=gh, seed=seed)
    pcs = partition(P["gw"], P["gh"], random.Random(P["seed"]), sizes=(2, 2, 3, 3, 4))
    if P["order"] == "rows":
        pcs.sort(key=lambda p: (min(y for _, y in p), min(x for x, _ in p)))
    elif P["order"] == "spiral":
        cx, cy = (P["gw"] - 1) / 2, (P["gh"] - 1) / 2
        pcs.sort(key=lambda p: -max((x - cx) ** 2 + (y - cy) ** 2 for x, y in p))
    else:
        random.Random(P["seed"] + 1).shuffle(pcs)
    return pcs


def schedule(P):
    """Per board: (start time, gap between pieces, n pieces); each board plays faster."""
    out, t = [], 0.5
    for b, (gw, gh, sd) in enumerate(boards(P)):
        n = len(_pieces(P, gw, gh, sd))
        gap = [0.7, 0.5, 0.38][b]
        out.append((t, gap, n))
        t += n * gap + 1.9
    return out, t + 0.6


def plan(P):
    sch, T = schedule(P)
    return [{"frames": int(T * 30), "label": "", "sub": "", "single": True, "n": sum(x[2] for x in sch), "gap": sch[0][1]}]


def hud(P, shot, t):
    sch, T = schedule(P)
    b = max([i for i, (t0, g, n) in enumerate(sch) if t0 - 0.9 <= t] or [0])
    gw, gh, _ = boards(P)[b]
    return [("Until the hole is gone", 200, 70), (f"Board {b + 1} of 3  ({gw}x{gh})", 300, 50)]


def facts(P):
    n = plan(P)[0]["n"]
    names = {"rosewood": "rose-wood", "ash": "ash-wood", "walnut": "walnut", "mixed_wood": "wooden",
             "pastel": "pastel", "marble": "marble"}
    return {"pieces": n, "look": names[P["look"]], "grid": f"{P['gw']}x{P['gh']}", "move": P["move"],
            "stages": [f"{gw}x{gh}" for gw, gh, _ in boards(P)], "topic": "perfect fit"}


def build(P, shot, quality):
    import math
    import random
    from simlab.common.polyomino import outline
    from simlab.three_d import bl, kit
    pal = kit.setup(P, shot, quality, samples=24)
    c = P["cell"]
    th = 0.07                                  # piece height = slot depth
    top = 0.16                                 # board top surface
    stone = P["look"] in ("marble", "pastel")
    board_m = (bl.textured("board", "concrete") if stone else
               (bl.wood_material("board", "#6e4a33", "#4a2f1f", scale=1.6, rough=.5) if P["look"] == "ash"
                else bl.wood_material("board", "#efe6d8", "#cdbb9f", scale=1.6, rough=.5)))
    woods = {"rosewood": [("#b5654a", "#7a3a2a"), ("#c97a5a", "#8c4a33")], "ash": [("#e2cfa9", "#b89c70"), ("#cfb084", "#a3804f")],
             "walnut": [("#8a5a3b", "#4e3020"), ("#a06c47", "#63402a")],
             "mixed_wood": [("#e2cfa9", "#b89c70"), ("#b5654a", "#7a3a2a"), ("#8a5a3b", "#4e3020"), ("#d39b62", "#9c6634")]}
    gold_m = bl.textured("goldpiece", "gold")
    cols = pal["cols"]
    events = []
    sch, T = schedule(P)
    bds = boards(P)
    rng = random.Random(P["seed"] + 7)
    shrink = 0.0025
    # boards sit side by side along x, biggest last
    widths = [gw * c + 2 * max(0.22, c * 1.2) for gw, gh, _ in bds]
    xs, x = [], 0.0
    for wdt in widths:
        xs.append(x + wdt / 2)
        x += wdt + 0.35
    cam = None
    for b, (gw, gh, sd) in enumerate(bds):
        OX = xs[b]
        W, D = gw * c, gh * c
        rim = max(0.22, c * 1.2)
        base = bl.prism(f"base{b}", [(-W / 2 - rim, -D / 2 - rim), (W / 2 + rim, -D / 2 - rim),
                                     (W / 2 + rim, D / 2 + rim), (-W / 2 - rim, D / 2 + rim)], 0.0, top - th, bevel=0.01, loc=(OX, 0, 0))
        bl.assign(base, board_m)
        for (x0, y0, x1, y1) in [(-W / 2 - rim, -D / 2 - rim, W / 2 + rim, -D / 2), (-W / 2 - rim, D / 2, W / 2 + rim, D / 2 + rim),
                                 (-W / 2 - rim, -D / 2, -W / 2, D / 2), (W / 2, -D / 2, W / 2 + rim, D / 2)]:
            rl = bl.prism("rail", [(x0, y0), (x1, y0), (x1, y1), (x0, y1)], top - th, th, bevel=0.004, loc=(OX, 0, 0))
            bl.assign(rl, board_m)
        pcs = _pieces(P, gw, gh, sd)
        n = len(pcs)
        t0, gap, _ = sch[b]
        for i, cells in enumerate(pcs):
            poly = outline(cells)
            cxs = sum(xx + .5 for xx, _ in cells) / len(cells)
            cys = sum(yy + .5 for _, yy in cells) / len(cells)
            pts = []
            for (xx, yy) in poly:
                dx, dy = xx - cxs, yy - cys
                pts.append((dx * c - math.copysign(shrink, dx) if abs(dx) > 1e-9 else 0.0,
                            dy * c - math.copysign(shrink, dy) if abs(dy) > 1e-9 else 0.0))
            o = bl.prism(f"piece{b}_{i}", pts, 0.0, th - 0.001, bevel=0.006)
            last = (b == len(bds) - 1) and (i == n - 1)
            if last:
                m = gold_m
            elif P["look"] in woods:
                lt, dk = woods[P["look"]][i % len(woods[P["look"]])]
                m = bl.wood_material(f"pw{b}_{i}", lt, dk, scale=2.4, rot=rng.choice([0.0, 1.5708]))
            else:
                f = i / max(1, n - 1) * (len(cols) - 1)
                m = bl.material(f"pp{b}_{i}", cols[min(int(round(f)), len(cols) - 1)], "plastic", rough=.35)
            bl.assign(o, m)
            X = OX + (cxs - gw / 2) * c
            Y = (cys - gh / 2) * c
            Z = top - th
            tl = t0 + i * gap
            fl = int(round(tl * 30)) + 1
            mv = P["move"]
            if mv == "slide":
                side = rng.choice([(-1, 0), (1, 0), (0, -1), (0, 1)])
                far = (W / 2 + rim + 0.5) if side[0] else (D / 2 + rim + 0.5)
                keys = [(fl - 16, (X + side[0] * far, Y + side[1] * far, top + 0.002), 0.0),
                        (fl - 4, (X, Y, top + 0.002), 0.0), (fl, (X, Y, Z), 0.0)]
            else:
                hgt = 0.9
                spin = (math.pi / 2 if mv == "spin" else 0.0) * rng.choice([-1, 1])
                n_fall = int(round(math.sqrt(2 * hgt / 9.81) * 30))
                keys = [(fl - n_fall - 3, (X, Y, Z + hgt), spin)]
                for k in range(1, n_fall + 1):
                    tt = k / 30
                    frac = min(1.0, (9.81 * tt * tt / 2) / hgt)
                    keys.append((fl - n_fall + k, (X, Y, Z + hgt * (1 - frac)), spin * (1 - frac) ** 2))
                keys.append((fl + 2, (X, Y, Z + 0.004), 0.0))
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
            lastp = i == n - 1
            events.append({"t": tl, "kind": "wood", "intensity": 0.9 if lastp else 0.65, "pitch": 380 + 40 * (i % 8) + 60 * b})
            if lastp:
                events.append({"t": tl + 0.03, "kind": "tick", "intensity": 0.7, "pitch": 2400.0})
                events.append({"t": tl + 0.1, "kind": "note", "timbre": "bell", "intensity": 0.5 + 0.15 * b, "pitch": 660.0 * 1.26 ** b})
        # camera: framed on this board from shortly before its first piece to its last
        sdx = P["cam_side"]
        R_ = max(W, D) + 2 * rim
        loc = (OX + sdx * R_ * 1.1, -R_ * 1.25, R_ * 1.55)
        tgt = (OX, 0.02, top - 0.05)
        if cam is None:
            cam = kit.cam(loc, tgt, lens=40)
        # hold on this board from before its first piece starts falling until its last one lands,
        # then glide (never cut) to the next board; key windows never overlap
        f_in = 1 if b == 0 else max(1, int((t0 - 0.7) * 30))
        f_out = int((t0 + (n - 1) * gap + 0.45) * 30)
        bl.key_cam(cam, f_in, loc, tgt)
        bl.key_cam(cam, max(f_in + 1, f_out), loc, tgt)
    return {"track": [], "events": events}
