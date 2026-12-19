"""Pinwheel fit: wooden tables slide in from four sides, swirling into a pinwheel, until the
square hole is gone - one ring, then two, then three, and the last centre piece is GOLD.
Recreates the "tables slide into a pinwheel until the hole is gone" format (satisfyingshortly,
4.1M views, Dec 2026) with our own boards. Keyframed slides with a small drop and settle."""
NAME = "pinwheel_fit"
DIRECT = True

LOOKS = ["ash", "rosewood", "walnut", "mixed_wood", "mixed_wood", "pastel"]


def sample_params(rng):
    from simlab.three_d import kit
    return {"look": str(rng.choice(LOOKS)), "pal": kit.pal_param(rng), "core": float(rng.uniform(0.16, 0.22)),
            "ring": float(rng.uniform(0.15, 0.2)), "spin": int(rng.choice([-1, 1])), "seed": int(rng.integers(1 << 30)),
            "cam_side": float(rng.uniform(-0.5, 0.5)), "rings": [1, 2, 3]}


def _layout(P, k):
    """Pieces of a board with k rings: [(ring, idx, (x0, y0, x1, y1))] outermost ring first, then the core."""
    S = [P["core"]]
    for _ in range(k):
        S.append(S[-1] + 2 * P["ring"])
    out = []
    for r in range(k, 0, -1):
        Sk, sk = S[r], S[r - 1]
        a, b = (Sk - sk) / 2, (Sk + sk) / 2
        h = Sk / 2
        rects = [(-h, -h, -h + b, -h + a), (h - a, -h, h, -h + b), (h - b, h - a, h, h), (-h, h - b, -h + a, h)]
        if P["spin"] < 0:               # mirror the pinwheel
            rects = [(-x1, y0, -x0, y1) for (x0, y0, x1, y1) in rects]
        for i, rc in enumerate(rects):
            out.append((k - r, i, rc))
    c = P["core"] / 2
    out.append((k, 0, (-c, -c, c, c)))
    return out, S[-1]


def schedule(P):
    out, t = [], 0.5
    for b, k in enumerate(P["rings"]):
        n = 4 * k + 1
        gap = [0.62, 0.42, 0.32][b]
        out.append((t, gap, n))
        t += n * gap + 1.8
    return out, t + 0.6


def plan(P):
    sch, T = schedule(P)
    return [{"frames": int(T * 30), "label": "", "sub": "", "single": True, "n": sum(x[2] for x in sch)}]


def hud(P, shot, t):
    sch, T = schedule(P)
    b = max([i for i, (t0, g, n) in enumerate(sch) if t0 - 0.9 <= t] or [0])
    k = P["rings"][b]
    return [("Until the hole is gone", 200, 70), (f"Board {b + 1} of 3  ({4 * k + 1} pieces)", 300, 50)]


def facts(P):
    names = {"rosewood": "rose-wood", "ash": "ash-wood", "walnut": "walnut", "mixed_wood": "wooden", "pastel": "pastel"}
    return {"pieces": plan(P)[0]["n"], "look": names[P["look"]], "rings": P["rings"], "move": "pinwheel",
            "stages": [f"{4 * k + 1} pieces" for k in P["rings"]], "topic": "pinwheel fit"}


def build(P, shot, quality):
    import random
    from simlab.three_d import bl, kit
    pal = kit.setup(P, shot, quality, samples=24)
    th, top = 0.07, 0.16
    rng = random.Random(P["seed"])
    board_m = (bl.wood_material("board", "#6e4a33", "#4a2f1f", scale=1.6, rough=.5) if P["look"] in ("ash", "pastel")
               else bl.wood_material("board", "#efe6d8", "#cdbb9f", scale=1.6, rough=.5))
    woods = {"rosewood": [("#b5654a", "#7a3a2a"), ("#c97a5a", "#8c4a33")], "ash": [("#e2cfa9", "#b89c70"), ("#cfb084", "#a3804f")],
             "walnut": [("#8a5a3b", "#4e3020"), ("#a06c47", "#63402a")],
             "mixed_wood": [("#e2cfa9", "#b89c70"), ("#b5654a", "#7a3a2a"), ("#8a5a3b", "#4e3020"), ("#d39b62", "#9c6634")]}
    gold_m = bl.textured("goldpiece", "gold")
    sch, T = schedule(P)
    events, cam = [], None
    shrink = 0.0025
    xs, x = [], 0.0
    for k in P["rings"]:
        S = P["core"] + 2 * P["ring"] * k
        w = S + 2 * 0.25
        xs.append(x + w / 2)
        x += w + 0.5 + S
    for b, k in enumerate(P["rings"]):
        OX = xs[b]
        pieces, S = _layout(P, k)
        rim = 0.25
        h = S / 2
        base = bl.prism(f"base{b}", [(-h - rim, -h - rim), (h + rim, -h - rim), (h + rim, h + rim), (-h - rim, h + rim)],
                        0.0, top - th, bevel=0.01, loc=(OX, 0, 0))
        bl.assign(base, board_m)
        for (x0, y0, x1, y1) in [(-h - rim, -h - rim, h + rim, -h), (-h - rim, h, h + rim, h + rim),
                                 (-h - rim, -h, -h, h), (h, -h, h + rim, h)]:
            rl = bl.prism("rail", [(x0, y0), (x1, y0), (x1, y1), (x0, y1)], top - th, th, bevel=0.004, loc=(OX, 0, 0))
            bl.assign(rl, board_m)
        t0, gap, n = sch[b]
        for j, (ring, i, (x0, y0, x1, y1)) in enumerate(pieces):
            core = ring == k
            cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
            hw, hd = (x1 - x0) / 2 - shrink, (y1 - y0) / 2 - shrink
            o = bl.prism(f"p{b}_{j}", [(-hw, -hd), (hw, -hd), (hw, hd), (-hw, hd)], 0.0, th - 0.001, bevel=0.006)
            if core and b == len(P["rings"]) - 1:
                m = gold_m
            elif P["look"] == "pastel":
                m = bl.material(f"pp{b}_{j}", pal["cols"][(ring * 4 + i) % len(pal["cols"])], "plastic", rough=.35)
            else:
                lt, dk = woods[P["look"]][(ring + i) % len(woods[P["look"]])]
                m = bl.wood_material(f"pw{b}_{j}", lt, dk, scale=2.4, rot=(0.0 if hw > hd else 1.5708))
            bl.assign(o, m)
            tl = t0 + j * gap
            fl = int(round(tl * 30)) + 1
            Z = top - th
            if core:
                # the centre piece drops straight in from above
                hgt = 0.7
                nf = 11
                keys = [(fl - nf - 3, (OX + cx, cy, Z + hgt))]
                for q in range(1, nf + 1):
                    u = q / nf
                    keys.append((fl - nf + q, (OX + cx, cy, Z + hgt * (1 - u * u))))
            else:
                # slide along the long side, in the swirl direction, over the board, then drop in
                long_x = hw > hd
                d = 1
                dirs = [(-1, 0), (0, -1), (1, 0), (0, 1)]
                dx, dy = dirs[i]
                if P["spin"] < 0:
                    dx = -dx
                if long_x and dx == 0 or (not long_x and dy == 0):
                    dx, dy = dy, dx
                far = S * 0.6 + 0.3
                near = 2 * max(hw, hd) * 0.55
                keys = [(fl - 20, (OX + cx + dx * far * d, cy + dy * far * d, top + 0.45)),
                        (fl - 11, (OX + cx + dx * near, cy + dy * near, top + 0.002)),
                        (fl - 5, (OX + cx + dx * 0.02, cy + dy * 0.02, top + 0.002)),
                        (fl - 2, (OX + cx, cy, top + 0.004))]
            keys += [(fl, (OX + cx, cy, Z + 0.004)), (fl + 3, (OX + cx, cy, Z))]
            o.location = keys[0][1]
            o.keyframe_insert("location", frame=1)
            for fr, loc in keys:
                o.location = loc
                o.keyframe_insert("location", frame=max(1, fr))
            o.hide_render = True
            o.keyframe_insert("hide_render", frame=1)
            o.hide_render = False
            o.keyframe_insert("hide_render", frame=max(1, keys[0][0]))
            lastp = j == len(pieces) - 1
            events.append({"t": tl, "kind": "wood", "intensity": 0.9 if lastp else 0.6, "pitch": 360 + 50 * (j % 8) + 60 * b})
            if lastp:
                events.append({"t": tl + 0.03, "kind": "tick", "intensity": 0.7, "pitch": 2400.0})
                events.append({"t": tl + 0.1, "kind": "note", "timbre": "bell", "intensity": 0.5 + 0.15 * b, "pitch": 660.0 * 1.26 ** b})
        R_ = S + 2 * rim + 0.5
        loc = (OX + P["cam_side"] * R_, -R_ * 1.2, R_ * 1.6)
        tg = (OX, 0.0, top - 0.05)
        if cam is None:
            cam = kit.cam(loc, tg, lens=40)
        f_in = 1 if b == 0 else max(1, int((t0 - 0.8) * 30))
        f_out = int((t0 + (n - 1) * gap + 0.45) * 30)
        bl.key_cam(cam, f_in, loc, tg)
        bl.key_cam(cam, max(f_in + 1, f_out), loc, tg)
    return {"track": [], "events": events}
