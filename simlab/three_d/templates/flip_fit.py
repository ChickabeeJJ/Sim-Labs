"""Flip fit: wooden tables lie on the board beside their slot and flip over, one by one, into it
until the hole is gone - three boards, each bigger and faster, the last piece GOLD.
Recreates the "tables flip into the hole and fit perfectly" format (satisfyingshortly, 5.5M views,
Nov 2026) with our own pieces. Keyframed hinge motion, gravity-eased, with a small settle."""
NAME = "flip_fit"
DIRECT = True

from simlab.three_d.templates import perfect_fit as _pf  # noqa: E402

LOOKS = ["rosewood", "ash", "walnut", "mixed_wood", "mixed_wood"]


def sample_params(rng):
    from simlab.three_d import kit
    g = _pf.GRIDS[int(rng.integers(len(_pf.GRIDS)))]
    return {"gw": g[0], "gh": g[1], "look": str(rng.choice(LOOKS)), "seed": int(rng.integers(1 << 30)),
            "pal": kit.pal_param(rng), "cell": float(rng.uniform(0.17, 0.2)),
            "order": str(rng.choice(["random", "rows", "spiral"])), "cam_side": float(rng.uniform(-0.6, 0.6)),
            "hinge": str(rng.choice(["inward", "outward"]))}


def schedule(P):
    out, t = [], 0.5
    for b, (gw, gh, sd) in enumerate(_pf.boards(P)):
        n = len(_pf._pieces(P, gw, gh, sd))
        gap = [0.75, 0.52, 0.4][b]
        out.append((t, gap, n))
        t += n * gap + 1.9
    return out, t + 0.6


def plan(P):
    sch, T = schedule(P)
    return [{"frames": int(T * 30), "label": "", "sub": "", "single": True, "n": sum(x[2] for x in sch), "gap": sch[0][1]}]


def hud(P, shot, t):
    sch, T = schedule(P)
    b = max([i for i, (t0, g, n) in enumerate(sch) if t0 - 0.9 <= t] or [0])
    gw, gh, _ = _pf.boards(P)[b]
    return [("Flip until the hole is gone", 200, 66), (f"Board {b + 1} of 3  ({gw}x{gh})", 300, 50)]


def facts(P):
    n = plan(P)[0]["n"]
    names = {"rosewood": "rose-wood", "ash": "ash-wood", "walnut": "walnut", "mixed_wood": "wooden"}
    return {"pieces": n, "look": names[P["look"]], "grid": f"{P['gw']}x{P['gh']}", "move": "flip",
            "stages": [f"{gw}x{gh}" for gw, gh, _ in _pf.boards(P)], "topic": "flip fit"}


def build(P, shot, quality):
    import math
    import random
    from simlab.common.polyomino import outline
    from simlab.three_d import bl, kit
    kit.setup(P, shot, quality, samples=24)
    c = P["cell"]
    th = 0.07
    top = 0.16
    board_m = (bl.wood_material("board", "#6e4a33", "#4a2f1f", scale=1.6, rough=.5) if P["look"] == "ash"
               else bl.wood_material("board", "#efe6d8", "#cdbb9f", scale=1.6, rough=.5))
    woods = {"rosewood": [("#b5654a", "#7a3a2a"), ("#c97a5a", "#8c4a33")], "ash": [("#e2cfa9", "#b89c70"), ("#cfb084", "#a3804f")],
             "walnut": [("#8a5a3b", "#4e3020"), ("#a06c47", "#63402a")],
             "mixed_wood": [("#e2cfa9", "#b89c70"), ("#b5654a", "#7a3a2a"), ("#8a5a3b", "#4e3020"), ("#d39b62", "#9c6634")]}
    gold_m = bl.textured("goldpiece", "gold")
    events = []
    sch, T = schedule(P)
    bds = _pf.boards(P)
    rng = random.Random(P["seed"] + 9)
    shrink = 0.0025
    widths = [gw * c + 2 * max(0.22, c * 1.2) for gw, gh, _ in bds]
    xs, x = [], 0.0
    for wdt in widths:
        xs.append(x + wdt / 2)
        x += wdt + 0.35 + 4 * c          # extra room: pieces lie beside the board before they flip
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
        pcs = _pf._pieces(P, gw, gh, sd)
        n = len(pcs)
        t0, gap, _ = sch[b]
        for i, cells in enumerate(pcs):
            poly = outline(cells)
            cxs = sum(xx + .5 for xx, _ in cells) / len(cells)
            cys = sum(yy + .5 for _, yy in cells) / len(cells)
            # target outline in board coordinates (metres, board centre = 0)
            tgt = []
            for (xx, yy) in poly:
                dx, dy = xx - cxs, yy - cys
                tgt.append(((xx - gw / 2) * c - (math.copysign(shrink, dx) if abs(dx) > 1e-9 else 0.0),
                            (yy - gh / 2) * c - (math.copysign(shrink, dy) if abs(dy) > 1e-9 else 0.0)))
            xmin, xmax = min(p[0] for p in tgt), max(p[0] for p in tgt)
            ymin, ymax = min(p[1] for p in tgt), max(p[1] for p in tgt)
            mx, my = (xmin + xmax) / 2, (ymin + ymax) / 2
            # hinge on the side facing the board centre (inward) or the nearest rim (outward)
            sides = {"+x": -mx, "-x": mx, "+y": -my, "-y": my}
            if P["hinge"] == "outward":
                sides = {k: -v for k, v in sides.items()}
            side = max(sides, key=lambda k: (sides[k], rng.random()))
            if side == "+x":
                hx, hy = xmax, my
                loc_pts = [(2 * xmax - px - hx, py - hy) for px, py in tgt]
            elif side == "-x":
                hx, hy = xmin, my
                loc_pts = [(2 * xmin - px - hx, py - hy) for px, py in tgt]
            elif side == "+y":
                hx, hy = mx, ymax
                loc_pts = [(px - hx, 2 * ymax - py - hy) for px, py in tgt]
            else:
                hx, hy = mx, ymin
                loc_pts = [(px - hx, 2 * ymin - py - hy) for px, py in tgt]
            o = bl.prism(f"piece{b}_{i}", loc_pts, 0.0, th - 0.001, bevel=0.006)
            last = (b == len(bds) - 1) and (i == n - 1)
            if last:
                m = gold_m
            else:
                lt, dk = woods[P["look"]][i % len(woods[P["look"]])]
                m = bl.wood_material(f"pw{b}_{i}", lt, dk, scale=2.4, rot=rng.choice([0.0, 1.5708]))
            bl.assign(o, m)
            # rotation that carries the lying piece over the hinge into the slot
            ax, sgn = {"+x": (1, -1), "-x": (1, 1), "+y": (0, 1), "-y": (0, -1)}[side]

            def rot(a, ax=ax, sgn=sgn):
                r = [0.0, 0.0, 0.0]
                r[ax] = sgn * a
                return tuple(r)

            HZ = top
            o.location = (OX + hx, hy, HZ)
            tl = t0 + i * gap                     # moment it lands
            fl = int(round(tl * 30)) + 1
            n_flip = 13                           # ~0.43 s flip
            appear = fl - n_flip - 10
            keys = [(appear, 0.0), (fl - n_flip, 0.0)]
            for k in range(1, n_flip + 1):
                u = k / n_flip
                keys.append((fl - n_flip + k, math.pi * (0.35 * u + 0.65 * u * u)))   # slow lift, falls faster
            keys += [(fl + 2, math.pi - 0.035), (fl + 4, math.pi)]
            o.rotation_euler = rot(0.0)
            o.keyframe_insert("rotation_euler", frame=1)
            for fr, a in keys:
                o.rotation_euler = rot(a)
                o.keyframe_insert("rotation_euler", frame=max(1, fr))
            # the piece slides in from the side just before it flips
            o.location = (OX + hx + (0.0 if ax == 0 else 0.0), hy, HZ + 0.25)
            o.keyframe_insert("location", frame=max(1, appear))
            o.location = (OX + hx, hy, HZ)
            o.keyframe_insert("location", frame=max(1, appear + 7))
            o.hide_render = True
            o.keyframe_insert("hide_render", frame=1)
            o.hide_render = False
            o.keyframe_insert("hide_render", frame=max(1, appear))
            lastp = i == n - 1
            events.append({"t": (appear + 7) / 30, "kind": "tick", "intensity": 0.25, "pitch": 900.0})
            events.append({"t": tl, "kind": "wood", "intensity": 0.9 if lastp else 0.65, "pitch": 380 + 40 * (i % 8) + 60 * b})
            if lastp:
                events.append({"t": tl + 0.03, "kind": "tick", "intensity": 0.7, "pitch": 2400.0})
                events.append({"t": tl + 0.1, "kind": "note", "timbre": "bell", "intensity": 0.5 + 0.15 * b, "pitch": 660.0 * 1.26 ** b})
        sdx = P["cam_side"]
        R_ = max(W, D) + 2 * rim + 2 * c
        loc = (OX + sdx * R_ * 1.1, -R_ * 1.25, R_ * 1.55)
        tgtc = (OX, 0.02, top - 0.05)
        if cam is None:
            cam = kit.cam(loc, tgtc, lens=40)
        f_in = 1 if b == 0 else max(1, int((t0 - 0.9) * 30))
        f_out = int((t0 + (n - 1) * gap + 0.45) * 30)
        bl.key_cam(cam, f_in, loc, tgtc)
        bl.key_cam(cam, max(f_in + 1, f_out), loc, tgtc)
    return {"track": [], "events": events}
