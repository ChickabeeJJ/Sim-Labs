"""Shape sorter: precision 3D geometric blocks tumble, roll, spin, and click flush into a sculpted
board until zero gap remains, finishing with a glowing GOLD keystone piece.

Inspired by the highest-performing 3D satisfying formats ("Four ring blocks tumble in and close the
pit", "Shape blocks zip the long slot shut", "Every puzzle cube rolls into its spot") with 4 totally
distinct mechanical modes and 5 luxury material themes so no two videos ever look identical.
Procedural (DIRECT = True) for crisp Cycles lighting and fast parallel rendering."""
from __future__ import annotations

import math
from pathlib import Path

NAME = "shape_sorter"
DIRECT = True
FPS = 30

MODES = ["ring_pit", "zipper_slot", "hex_hive", "cube_roll"]
THEMES = {
    "rosewood_brass": {
        "bg": "#e4ded6", "board": ("wood", "#efe6d8", "#cdbb9f"),
        "pieces": [("wood", "#b5654a", "#7a3a2a"), ("wood", "#c97a5a", "#8c4a33"), ("wood", "#964d36", "#5e2b1d")],
        "dark": False,
    },
    "marble_gold": {
        "bg": "#1a1c24", "board": ("marble", "#2a2d36", "#585d6b"),
        "pieces": [("marble", "#f3f1ec", "#86827c"), ("marble", "#e2dcd3", "#746d65"), ("ceramic", "#4ea8de", None)],
        "dark": True,
    },
    "terracotta_oak": {
        "bg": "#e9dfd3", "board": ("marble", "#f2eee8", "#a8a199"),
        "pieces": [("terracotta", "#e07a5f", "#9e4833"), ("wood", "#d9a66b", "#9a6233"), ("slate", "#3d6b73", "#23444a")],
        "dark": False,
    },
    "pastel_studio": {
        "bg": "#d8dae2", "board": ("concrete", "#b4b7be", None),
        "pieces": [("ceramic", "#ff5e78", None), ("ceramic", "#ffd166", None), ("ceramic", "#59c3ff", None), ("ceramic", "#7ee08a", None)],
        "dark": False,
    },
    "obsidian_neon": {
        "bg": "#13151c", "board": ("slate", "#22252e", "#14161c"),
        "pieces": [("glossy", "#ff4d8d", None), ("glossy", "#4cc9f0", None), ("glossy", "#a77bff", None), ("glossy", "#5ee6c9", None)],
        "dark": True,
    },
}


MODE_TITLES = {
    "ring_pit": "Ring Pit",
    "zipper_slot": "Zipper Slot",
    "hex_hive": "Hex Hive",
    "cube_roll": "Cube Roll",
}
MODE_ACCENTS = {
    "ring_pit": (235, 168, 72),
    "zipper_slot": (78, 178, 245),
    "hex_hive": (228, 128, 92),
    "cube_roll": (168, 132, 248),
}


def _boards_for(P):
    """Return the 3-board specification list for a shape_sorter job (handles legacy single-mode params too)."""
    if "boards" in P and len(P["boards"]) == 3:
        return P["boards"]
    # Backward compatibility if caller passed single mode/theme override
    first_mode = P.get("mode", "ring_pit")
    first_theme = P.get("theme", "rosewood_brass")
    other_modes = [m for m in MODES if m != first_mode]
    theme_names = sorted(THEMES)
    other_themes = [t for t in theme_names if t != first_theme]
    n_map = {"ring_pit": 10, "zipper_slot": 10, "hex_hive": 12, "cube_roll": 9}
    modes = [first_mode, other_modes[0], other_modes[1]]
    themes = [first_theme, other_themes[0], other_themes[1]]
    return [
        {"mode": m, "theme": th, "count": int(P.get("count", n_map[m]) if idx == 0 else n_map[m])}
        for idx, (m, th) in enumerate(zip(modes, themes))
    ]


def sample_params(rng):
    modes = list(rng.choice(MODES, size=3, replace=False))
    theme_names = sorted(THEMES)
    themes = list(rng.choice(theme_names, size=3, replace=False))
    n_map = {"ring_pit": [10, 12], "zipper_slot": [10, 12], "hex_hive": [12, 15], "cube_roll": [9, 12]}
    boards = [
        {"mode": str(m), "theme": str(th), "count": int(rng.choice(n_map[str(m)]))}
        for m, th in zip(modes, themes)
    ]
    return {
        "boards": boards,
        "mode": boards[0]["mode"],
        "theme": boards[0]["theme"],
        "count": boards[0]["count"],
        "gap_s": float(rng.uniform(0.32, 0.40)),
        "cam_side": float(rng.uniform(-0.28, 0.28)),
        "root": float(rng.choice([220.0, 261.63, 293.66])),
        "seed": int(rng.integers(1 << 30)),
    }


def _board_seconds(b, gap_s):
    return 0.40 + b["count"] * gap_s + 1.55


def plan(P):
    boards = _boards_for(P)
    gap_s = float(P.get("gap_s", 0.36))
    shots = []
    for idx, b in enumerate(boards):
        T = _board_seconds(b, gap_s)
        dark = THEMES[b["theme"]]["dark"]
        shots.append({
            "frames": int(T * FPS),
            "label": "",
            "sub": "",
            "stage": idx,
            "total": len(boards),
            "mode": b["mode"],
            "theme": b["theme"],
            "count": int(b["count"]),
            "dark": dark,
        })
    return shots


def hud(P, shot, t):
    return []


def overlay(img, P, shot, t):
    """Studio-grade minimalist HUD showing Board 1..3 of 3, live fit counter, and hairline progress."""
    from simlab.three_d import hud_ui

    mode = shot["mode"]
    dark = shot.get("dark", THEMES[shot["theme"]]["dark"])
    n = shot["count"]
    gap = float(P.get("gap_s", 0.36))
    k = min(n, max(0, int((t - 0.50) / gap) + 1))
    sealed = (k >= n and t >= 0.40 + n * gap + 0.35)
    accent = (242, 188, 52) if sealed else MODE_ACCENTS.get(mode, (235, 168, 72))

    hud_ui.draw_studio_header(
        img,
        eyebrow=f"PERFECT FIT  ·  BOARD {shot['stage'] + 1} OF {shot['total']}",
        title=MODE_TITLES.get(mode, mode.replace("_", " ").title()),
        meta_text="PERFECT FIT" if sealed else f"{k} / {n} PIECES",
        accent=accent,
        light_text=dark,
        fill_frac=min(1.0, k / max(1, n)),
        y_top=160,
        title_size=86,
    )

    if sealed:
        t_seal = 0.40 + n * gap + 0.35
        pop = min(1.0, (t - t_seal) / 0.18)
        msg = "ALL 3 BOARDS SEALED" if shot["stage"] == shot["total"] - 1 else f"BOARD {shot['stage'] + 1} SEALED"
        hud_ui.draw_verdict_toast(img, msg, accent=(242, 188, 52), pop=pop, dark_bg=True, y=1588)

    hud_ui.draw_watermark(img, "@Sim-labz", light_text=dark, y=1726)
    return img


def fingerprint(P):
    bs = _boards_for(P)
    return {"boards": [(b["mode"], b["theme"]) for b in bs]}


def facts(P):
    bs = _boards_for(P)
    desc = {
        "ring_pit": "ring wedges",
        "zipper_slot": "chevron blocks",
        "hex_hive": "hex tiles",
        "cube_roll": "rolling cubes",
    }
    return {
        "mode": bs[0]["mode"],
        "boards": [MODE_TITLES.get(b["mode"], b["mode"]) for b in bs],
        "stages": [MODE_TITLES.get(b["mode"], b["mode"]) for b in bs],
        "pieces": sum(b["count"] for b in bs),
        "look": bs[0]["theme"].replace("_", " "),
        "shape": desc[bs[0]["mode"]],
        "topic": "3-board perfect fit geometry",
    }


def _make_mat(spec, name, bl):
    kind, c1, c2 = spec
    if kind == "wood":
        return bl.wood_material(name, c1, c2 or "#7a4a24", scale=1.8, rough=0.38)
    if kind in ("marble", "terracotta", "slate"):
        return bl.stone_material(name, base=c1, vein=c2 or "#666666", kind=kind, scale=1.5, rough=0.22 if kind == "marble" else 0.48)
    if kind == "concrete":
        return bl.textured(name, "concrete", color=c1)
    return bl.material(name, c1, kind)


def _ease_out_cubic(u):
    u = max(0.0, min(1.0, u))
    return 1.0 - (1.0 - u) ** 3


def _ease_in_out(u):
    u = max(0.0, min(1.0, u))
    return u * u * (3.0 - 2.0 * u)


def build(P, shot, quality):
    import bpy
    from simlab.common.music import scale_freq
    from simlab.three_d import bl

    F = shot["frames"]
    mode = shot["mode"]
    th = THEMES[shot["theme"]]
    n = int(shot["count"])
    gap = float(P.get("gap_s", 0.36))

    bl.reset(frames=F, samples=18, quality=quality)
    bl.studio(th["bg"], light="dramatic" if th["dark"] else "soft", world_strength=0.55)

    board_m = _make_mat(th["board"], "board_m", bl)
    pmats = [_make_mat(sp, f"pm_{i}", bl) for i, sp in enumerate(th["pieces"])]
    gold_m = bl.textured("gold_key", "gold")

    animated = []   # list of callables(t)
    events = []
    t0 = 0.40

    if mode == "ring_pit":
        # Recessed circular pit in a thick square slab; outer ring wedges + inner ring + GOLD center plug
        R_out = 0.86
        R_mid = 0.50
        R_in = 0.22
        depth = 0.14
        top = 0.22

        # Sculpted slab with circular hole via boolean
        slab = bl.box("slab", (2.35, 2.35, top), (0, 0, top / 2), bevel=0.015)
        bpy.ops.mesh.primitive_cylinder_add(radius=R_out + 0.008, depth=depth * 2.2, vertices=72, location=(0, 0, top))
        cut = bpy.context.active_object
        bm = slab.modifiers.new("pit", "BOOLEAN")
        bm.object = cut
        bm.operation = "DIFFERENCE"
        bpy.context.view_layer.objects.active = slab
        for m in list(slab.modifiers):
            bpy.ops.object.modifier_apply(modifier=m.name)
        bpy.data.objects.remove(cut)
        bl.assign(slab, board_m)

        # Split wedges: outer ring (n-1 pieces split across 2 rings) + gold center plug
        n_out = max(6, (n - 1) * 2 // 3)
        n_mid = (n - 1) - n_out
        piece_specs = []
        for k in range(n_out):
            a0 = 2 * math.pi * k / n_out + 0.015
            a1 = 2 * math.pi * (k + 1) / n_out - 0.015
            piece_specs.append((R_mid + 0.008, R_out - 0.005, a0, a1, False))
        for k in range(n_mid):
            a0 = 2 * math.pi * k / n_mid + 0.02
            a1 = 2 * math.pi * (k + 1) / n_mid - 0.02
            piece_specs.append((R_in + 0.008, R_mid - 0.005, a0, a1, False))
        piece_specs.append((0.0, R_in - 0.004, 0.0, 2 * math.pi, True))

        for idx, (r0, r1, a0, a1, is_gold) in enumerate(piece_specs):
            if is_gold:
                bpy.ops.mesh.primitive_cylinder_add(radius=r1, depth=depth, vertices=48, location=(0, 0, top - depth / 2))
                o = bpy.context.active_object
                o.name = "plug_gold"
                bv = o.modifiers.new("b", "BEVEL"); bv.width = 0.008; bv.segments = 2
                bl.smooth(o)
                bl.assign(o, gold_m)
                target = (0.0, 0.0, top - depth / 2)
                amid = 0.0
            else:
                pts = []
                steps = 10
                for j in range(steps + 1):
                    a = a0 + (a1 - a0) * j / steps
                    pts.append((r1 * math.cos(a), r1 * math.sin(a)))
                for j in range(steps, -1, -1):
                    a = a0 + (a1 - a0) * j / steps
                    pts.append((r0 * math.cos(a), r0 * math.sin(a)))
                o = bl.prism(f"wedge_{idx}", pts, -depth / 2, depth, bevel=0.005)
                bl.assign(o, pmats[idx % len(pmats)])
                target = (0.0, 0.0, top - depth / 2)
                amid = (a0 + a1) / 2

            ts = t0 + idx * gap
            dur = 0.52 if not is_gold else 0.72

            def make_fn(obj=o, tgt=target, a=amid, t_start=ts, d=dur, gold=is_gold):
                def fn(t):
                    if t < t_start:
                        obj.location = (tgt[0], tgt[1], -10.0)
                        return
                    u = min(1.0, (t - t_start) / d)
                    if gold:
                        # Dramatic vertical spin-drop into the final hole
                        eu = _ease_out_cubic(u)
                        obj.location = (0.0, 0.0, tgt[2] + (1.0 - eu) * 1.45)
                        obj.rotation_euler = (0.0, 0.0, (1.0 - eu) * math.pi * 2.0)
                    else:
                        # Tumble in radially from outside the slab and click flat
                        eu = _ease_out_cubic(u)
                        rad = (1.0 - eu) * 1.15
                        arc_z = math.sin(u * math.pi) * 0.42 + (1.0 - eu) * 0.35
                        obj.location = (math.cos(a) * rad, math.sin(a) * rad, tgt[2] + arc_z)
                        tilt = (1.0 - eu) * (math.pi * 0.5)
                        obj.rotation_euler = (-math.sin(a) * tilt, math.cos(a) * tilt, 0.0)
                return fn

            animated.append(make_fn())
            events.append({"t": ts + dur * 0.96, "kind": "metal" if is_gold else "wood",
                           "intensity": 0.95 if is_gold else 0.55})
            events.append({"t": ts + dur * 0.96, "kind": "note", "timbre": "bell" if is_gold else "mallet",
                           "intensity": 0.9 if is_gold else 0.55,
                           "pitch": scale_freq(idx + (4 if is_gold else 0), P["root"], "pentatonic")})
        bl.camera((P["cam_side"] * 2.2, -2.55, 2.55), (0, 0.05, 0.12), lens=44)

    elif mode == "zipper_slot":
        # Long trench bordered by two rails; chevron blocks zip in alternately from left & right!
        L = 2.05
        slot_w = 0.68
        bh = 0.13
        top = 0.22
        base = bl.box("z_base", (slot_w + 0.9, L + 0.36, top - bh), (0, 0, (top - bh) / 2), bevel=0.01)
        bl.assign(base, board_m)
        for sx in (-slot_w / 2 - 0.22, slot_w / 2 + 0.22):
            rail = bl.box(f"z_rail_{sx}", (0.44, L + 0.36, bh), (sx, 0, top - bh / 2), bevel=0.008)
            bl.assign(rail, board_m)
        for sy in (-L / 2 - 0.09, L / 2 + 0.09):
            cap = bl.box(f"z_cap_{sy}", (slot_w + 0.9, 0.18, bh), (0, sy, top - bh / 2), bevel=0.008)
            bl.assign(cap, board_m)

        step_y = L / n
        for idx in range(n):
            is_gold = idx == n - 1
            cy = -L / 2 + (idx + 0.5) * step_y
            side = -1 if idx % 2 == 0 else 1
            # Angled parallelogram / chevron tile
            w_h = slot_w / 2 - 0.006
            d_h = step_y / 2 - 0.005
            skew = min(0.08, step_y * 0.35) * (0 if is_gold else side)
            pts = [(-w_h, -d_h), (w_h, -d_h + skew), (w_h, d_h + skew), (-w_h, d_h)]
            o = bl.prism(f"zb_{idx}", pts, -bh / 2, bh, bevel=0.005)
            bl.assign(o, gold_m if is_gold else pmats[idx % len(pmats)])

            ts = t0 + idx * gap
            dur = 0.48 if not is_gold else 0.7

            def make_fn(obj=o, y_tgt=cy, sd=side, t_start=ts, d=dur, gold=is_gold):
                def fn(t):
                    if t < t_start:
                        obj.location = (0, 0, -10.0)
                        return
                    u = min(1.0, (t - t_start) / d)
                    eu = _ease_out_cubic(u)
                    if gold:
                        obj.location = (0.0, y_tgt, top - bh / 2 + (1.0 - eu) * 1.35)
                        obj.rotation_euler = (0.0, 0.0, (1.0 - eu) * math.pi)
                    else:
                        ox = sd * (1.0 - eu) * 1.1
                        oz = math.sin(u * math.pi) * 0.36 + (1.0 - eu) * 0.25
                        obj.location = (ox, y_tgt, top - bh / 2 + oz)
                        obj.rotation_euler = (0.0, -sd * (1.0 - eu) * math.pi * 0.5, 0.0)
                return fn

            animated.append(make_fn())
            events.append({"t": ts + dur * 0.96, "kind": "metal" if is_gold else "wood",
                           "intensity": 0.95 if is_gold else 0.52, "pan": 0.0 if is_gold else side * 0.45})
            events.append({"t": ts + dur * 0.96, "kind": "note", "timbre": "bell" if is_gold else "mallet",
                           "intensity": 0.9 if is_gold else 0.55,
                           "pitch": scale_freq(idx + (4 if is_gold else 0), P["root"], "pentatonic")})
        bl.camera((P["cam_side"] * 2.0, -2.75, 2.35), (0, 0.05, 0.14), lens=44)

    elif mode == "hex_hive":
        # Honeycomb cluster of hexagonal tiles spiraling inward to a GOLD center hex
        hr = 0.21
        bh = 0.13
        top = 0.22
        coords = [(0, 0)]
        # Ring 1 (6 hexes) + Ring 2 (up to 12 hexes)
        dirs = [(1, 0), (1, -1), (0, -1), (-1, 0), (-1, 1), (0, 1)]
        for rad in (1, 2):
            q, r_ = -rad, rad
            for dq, dr in dirs:
                for _ in range(rad):
                    coords.append((q, r_))
                    q += dq
                    r_ += dr
        coords = coords[:n]
        # Fill outer-to-inner so the center (0,0) is the GOLD finale!
        coords = list(reversed(coords))

        def hex_xy(q, r_):
            return hr * 1.54 * q, hr * math.sqrt(3) * 1.02 * (r_ + q * 0.5)

        # Base tray
        base = bl.box("h_base", (2.4, 2.4, top - bh), (0, 0, (top - bh) / 2), bevel=0.015)
        bl.assign(base, board_m)
        # Subtle recessed border ring
        bpy.ops.mesh.primitive_cylinder_add(radius=1.18, depth=bh * 0.65, vertices=6, location=(0, 0, top - bh + bh * 0.32))
        rim_o = bpy.context.active_object
        rim_o.name = "h_rim_outer"
        bpy.ops.mesh.primitive_cylinder_add(radius=1.02, depth=bh * 1.5, vertices=6, location=(0, 0, top - bh + bh * 0.32))
        rim_i = bpy.context.active_object
        bm = rim_o.modifiers.new("hole", "BOOLEAN"); bm.object = rim_i; bm.operation = "DIFFERENCE"
        bpy.context.view_layer.objects.active = rim_o
        bpy.ops.object.modifier_apply(modifier="hole")
        bpy.data.objects.remove(rim_i)
        bl.assign(rim_o, board_m)

        hex_pts = [(hr * 0.94 * math.cos(math.pi / 3 * k), hr * 0.94 * math.sin(math.pi / 3 * k)) for k in range(6)]
        for idx, (q, r_) in enumerate(coords):
            is_gold = idx == len(coords) - 1
            hx, hy = hex_xy(q, r_)
            o = bl.prism(f"hex_{idx}", hex_pts, -bh / 2, bh, bevel=0.006)
            bl.assign(o, gold_m if is_gold else pmats[idx % len(pmats)])
            ts = t0 + idx * gap
            dur = 0.50 if not is_gold else 0.75

            def make_fn(obj=o, tx=hx, ty=hy, t_start=ts, d=dur, gold=is_gold):
                def fn(t):
                    if t < t_start:
                        obj.location = (0, 0, -10.0)
                        return
                    u = min(1.0, (t - t_start) / d)
                    eu = _ease_out_cubic(u)
                    obj.location = (tx, ty, top - bh / 2 + (1.0 - eu) * (1.4 if gold else 0.95))
                    obj.rotation_euler = (0.0, 0.0, (1.0 - eu) * math.pi * (2.0 / 3.0 if not gold else 1.0))
                return fn

            animated.append(make_fn())
            events.append({"t": ts + dur * 0.96, "kind": "metal" if is_gold else "wood",
                           "intensity": 0.95 if is_gold else 0.5, "pan": max(-0.8, min(0.8, hx))})
            events.append({"t": ts + dur * 0.96, "kind": "note", "timbre": "bell" if is_gold else "mallet",
                           "intensity": 0.9 if is_gold else 0.55,
                           "pitch": scale_freq(idx + (4 if is_gold else 0), P["root"], "pentatonic")})
        bl.camera((P["cam_side"] * 2.1, -2.5, 2.55), (0, 0.0, 0.14), lens=44)

    else:  # cube_roll
        # Precision cubes roll end-over-end across a deck and drop into matching pockets!
        cols = 3
        rows = max(3, n // 3)
        n = cols * rows
        s = 0.34
        gap_c = 0.03
        step = s + gap_c
        top = 0.36
        # Deck with grid of pockets
        deck_w = cols * step + 0.36
        deck_d = rows * step + 0.36
        base = bl.box("c_base", (deck_w, deck_d, top - s * 0.65), (0, 0, (top - s * 0.65) / 2), bevel=0.012)
        bl.assign(base, board_m)
        # Thin divider strips around pockets
        rail_h = s * 0.65
        for c_i in range(cols + 1):
            rx = -cols * step / 2 + c_i * step
            w_r = 0.18 if c_i in (0, cols) else gap_c * 0.85
            ox = rx + (-0.09 if c_i == 0 else (0.09 if c_i == cols else 0.0))
            st = bl.box(f"crx_{c_i}", (w_r, deck_d, rail_h), (ox, 0, top - rail_h / 2), bevel=0.004)
            bl.assign(st, board_m)
        for r_i in range(rows + 1):
            ry = -rows * step / 2 + r_i * step
            d_r = 0.18 if r_i in (0, rows) else gap_c * 0.85
            oy = ry + (-0.09 if r_i == 0 else (0.09 if r_i == rows else 0.0))
            st = bl.box(f"cry_{r_i}", (deck_w, d_r, rail_h), (0, oy, top - rail_h / 2), bevel=0.004)
            bl.assign(st, board_m)

        # Spiral order so center/last pocket gets GOLD
        cells = [(r_i, c_i) for r_i in range(rows) for c_i in range(cols)]
        for idx, (r_i, c_i) in enumerate(cells):
            is_gold = idx == len(cells) - 1
            tx = (c_i - (cols - 1) / 2) * step
            ty = (r_i - (rows - 1) / 2) * step
            tz = top - rail_h + s / 2
            o = bl.box(f"cb_{idx}", (s * 0.96, s * 0.96, s * 0.96), (tx, ty, -10.0), bevel=0.014)
            bl.assign(o, gold_m if is_gold else pmats[idx % len(pmats)])
            ts = t0 + idx * gap
            dur = 0.62 if not is_gold else 0.85
            side = -1 if c_i < cols / 2 else 1

            def make_fn(obj=o, x_t=tx, y_t=ty, z_t=tz, sd=side, t_start=ts, d=dur, gold=is_gold):
                def fn(t):
                    if t < t_start:
                        obj.location = (x_t, y_t, -10.0)
                        return
                    u = min(1.0, (t - t_start) / d)
                    if gold:
                        eu = _ease_out_cubic(u)
                        obj.location = (x_t, y_t, z_t + (1.0 - eu) * 1.5)
                        obj.rotation_euler = (0.0, 0.0, (1.0 - eu) * math.pi)
                    else:
                        # Two clean 90-degree edge-rolls (u in 0..0.72), then smooth vertical click-drop (0.72..1.0)
                        if u < 0.72:
                            ru = u / 0.72
                            k_step = int(ru * 2)
                            sub = (ru * 2) - k_step
                            ang = _ease_in_out(sub) * (math.pi / 2)
                            # True rolling cube center arc: corner radius = s*sqrt(2)/2
                            rem = (2 - k_step) * s
                            cx = x_t + sd * (rem - s * (0.5 + math.cos(math.pi / 4 + ang) * math.sqrt(0.5)))
                            cz = top + s * math.sin(math.pi / 4 + ang) * math.sqrt(0.5)
                            obj.location = (cx, y_t, cz)
                            obj.rotation_euler = (0.0, -sd * (k_step * math.pi / 2 + ang), 0.0)
                        else:
                            du = _ease_out_cubic((u - 0.72) / 0.28)
                            obj.location = (x_t, y_t, top + s / 2 + (z_t - (top + s / 2)) * du)
                            obj.rotation_euler = (0.0, 0.0, 0.0)
                return fn

            animated.append(make_fn())
            events.append({"t": ts + dur * 0.96, "kind": "metal" if is_gold else "wood",
                           "intensity": 0.95 if is_gold else 0.55, "pan": max(-0.7, min(0.7, tx))})
            events.append({"t": ts + dur * 0.96, "kind": "note", "timbre": "bell" if is_gold else "mallet",
                           "intensity": 0.9 if is_gold else 0.55,
                           "pitch": scale_freq(idx + (4 if is_gold else 0), P["root"], "pentatonic")})
        bl.camera((P["cam_side"] * 2.1, -2.65, 2.55), (0, 0.0, 0.22), lens=44)

    def apply(scene, *a):
        f = scene.frame_current + scene.frame_subframe - 1
        t = f / FPS
        for fn in animated:
            fn(t)

    bpy.app.handlers.frame_change_pre.clear()
    bpy.app.handlers.frame_change_pre.append(apply)
    apply(bpy.context.scene)

    return {"track": [], "events": events}
