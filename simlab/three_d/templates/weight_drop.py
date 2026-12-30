"""Weight drop test: escalating weights (e.g. 100 g -> 10 kg -> 500 kg -> 10 Tons -> 100 Tons)
drop onto a destructible 3D structure (glass bridge, wood tower, spring pad, or stacked ice layers).
Light weights bounce harmlessly; heavier ones flex, crack, punch through layers, and the ultra-heavy
finale obliterates the entire structure in a shower of flying debris.

Procedural/kinematic (DIRECT = True) for deterministic, fast Cycles renders across parallel CI chunks.
Massive variety across structures, weight scales, dropped shapes, and studio palettes so no two
videos look identical."""
from __future__ import annotations

import math
import random
from pathlib import Path

NAME = "weight_drop"
DIRECT = True
FPS = 30
STAGE_FRAMES = 84

FONT_BLACK = Path(__file__).resolve().parents[3] / "assets" / "fonts" / "InterDisplay-Black.otf"
FONT_BOLD = Path(__file__).resolve().parents[3] / "assets" / "fonts" / "Inter-Bold.otf"

SCALES = [
    ["100 g", "10 kg", "500 kg", "10 Tons", "100 Tons"],
    ["1 kg", "50 kg", "1 Ton", "50 Tons", "1,000 Tons"],
    ["50 g", "5 kg", "250 kg", "5 Tons", "NEUTRON STAR"],
    ["1 lb", "100 lb", "10,000 lb", "1M lb", "100M lb"],
]
STRUCTURES = ["glass_bridge", "wood_tower", "ice_layers", "spring_pad"]
DROPPERS = ["sphere", "cube", "anvil"]
BGS = ["#d8d9de", "#191b22", "#e6dfd4", "#1d222b"]

STAGE_MATS = [
    ("plastic", "#4cc9f0"),
    ("ceramic", "#7ee08a"),
    ("brushed", "#cfd4dc"),
    ("gold", "#e8b04a"),
    ("lava", "#ff5e1a"),
]


def sample_params(rng):
    sc_idx = int(rng.integers(len(SCALES)))
    return {
        "scale_idx": sc_idx,
        "weights": SCALES[sc_idx],
        "structure": str(rng.choice(STRUCTURES)),
        "dropper": str(rng.choice(DROPPERS)),
        "bg": str(rng.choice(BGS)),
        "seed": int(rng.integers(1 << 30)),
        "cam_side": float(rng.uniform(-0.35, 0.35)),
        "layers": int(rng.choice([4, 5])),
    }


def plan(P):
    ws = P["weights"]
    out = []
    for i, w in enumerate(ws):
        extra = 24 if i == len(ws) - 1 else 0
        out.append({
            "frames": STAGE_FRAMES + extra,
            "label": "",
            "sub": "",
            "stage": i,
            "total": len(ws),
            "weight": w,
        })
    return out


def fingerprint(P):
    return {"scale_idx": P["scale_idx"], "structure": P["structure"], "dropper": P["dropper"]}


def facts(P):
    ws = P["weights"]
    snames = {
        "glass_bridge": "glass bridge",
        "wood_tower": "wooden tower",
        "ice_layers": "ice layers",
        "spring_pad": "steel spring",
    }
    return {
        "weights": ws,
        "stages": ws,
        "structure": snames.get(P["structure"], P["structure"]),
        "dropper": P["dropper"],
        "topic": f"weight test on {snames.get(P['structure'], 'structure')}",
    }


def hud(P, shot, t):
    return []


def overlay(img, P, shot, t):
    """Crisp Shorts HUD: top challenge header, bold weight pill, and impact verdict."""
    from PIL import ImageDraw, ImageFont

    d = ImageDraw.Draw(img, "RGBA")
    dark = P["bg"].lstrip("#") < "6"
    W = img.width
    ws = P["weights"]
    i = shot["stage"]
    n = shot["total"]
    wtxt = shot["weight"]

    f_sub = ImageFont.truetype(str(FONT_BOLD), 42)
    f_big = ImageFont.truetype(str(FONT_BLACK), 84)
    f_tag = ImageFont.truetype(str(FONT_BLACK), 48)

    # Top title
    title = f"{ws[0]} vs {ws[-1]}"
    fg = (248, 248, 252, 255) if dark else (22, 24, 30, 255)
    sh = (0, 0, 0, 140) if dark else (255, 255, 255, 160)
    d.text((W // 2 + 2, 168 + 3), title, font=f_sub, fill=sh, anchor="mm")
    d.text((W // 2, 168), title, font=f_sub, fill=fg, anchor="mm")

    # Colour-coded weight pill (escalates from cyan -> green -> silver -> gold -> fiery red)
    pill_cols = [
        (36, 160, 220, 235),
        (42, 185, 105, 235),
        (90, 104, 128, 235),
        (225, 162, 28, 240),
        (232, 48, 42, 245),
    ]
    pcol = pill_cols[min(i, len(pill_cols) - 1)]
    tw = d.textlength(wtxt, font=f_big)
    pw = max(340, int(tw + 96))
    x0, y0, x1, y1 = (W - pw) // 2, 220, (W + pw) // 2, 344
    d.rounded_rectangle((x0, y0 + 6, x1, y1 + 6), radius=34, fill=(0, 0, 0, 95))
    d.rounded_rectangle((x0, y0, x1, y1), radius=34, fill=pcol, outline=(255, 255, 255, 210), width=4)
    d.text((W // 2, (y0 + y1) // 2 - 2), wtxt, font=f_big, fill=(255, 255, 255, 255), anchor="mm")

    # Stage progress dots
    dot_y = 378
    gap = 34
    sx = W // 2 - (n - 1) * gap // 2
    for k in range(n):
        cx = sx + k * gap
        r = 10 if k == i else 7
        col = pcol if k <= i else ((120, 124, 136, 140) if dark else (150, 154, 166, 160))
        d.ellipse((cx - r, dot_y - r, cx + r, dot_y + r), fill=col)

    # Impact verdict stamp after impact
    t_imp = 0.72
    if t > t_imp + 0.35:
        verdicts = {
            0: ("BOUNCED", (46, 185, 120, 235)),
            1: ("FLEXED", (55, 158, 225, 235)),
            2: ("CRACKED!", (235, 148, 24, 240)),
            3: ("SMASHED!", (235, 78, 35, 245)),
            4: ("OBLITERATED!", (215, 26, 46, 250)),
        }
        vtxt, vcol = verdicts[min(i, 4)]
        pop = min(1.0, (t - (t_imp + 0.35)) / 0.14)
        vw = int(d.textlength(vtxt, font=f_tag) + 72)
        vx0, vy0, vx1, vy1 = (W - vw) // 2, 1580, (W + vw) // 2, 1660
        alpha = int(pop * 240)
        d.rounded_rectangle((vx0, vy0, vx1, vy1), radius=24, fill=(vcol[0], vcol[1], vcol[2], alpha),
                            outline=(255, 255, 255, int(pop * 220)), width=3)
        d.text((W // 2, (vy0 + vy1) // 2), vtxt, font=f_tag, fill=(255, 255, 255, int(pop * 255)), anchor="mm")
    return img


def _build_dropper(P, stage, r, bl):
    import bpy
    kind = P["dropper"]
    if kind == "cube":
        o = bl.box("weight", (r * 1.75, r * 1.75, r * 1.75), (0, 0, 2.0), bevel=r * 0.14)
    elif kind == "anvil":
        # Stylized heavy weight / kettlebell-anvil silhouette
        bpy.ops.mesh.primitive_cylinder_add(radius=r * 1.05, depth=r * 1.5, vertices=48, location=(0, 0, 2.0))
        o = bpy.context.active_object
        o.name = "weight"
        bv = o.modifiers.new("bev", "BEVEL")
        bv.width = r * 0.16
        bv.segments = 3
        bl.smooth(o)
    else:
        bpy.ops.mesh.primitive_uv_sphere_add(radius=r, segments=48, ring_count=28, location=(0, 0, 2.0))
        o = bpy.context.active_object
        o.name = "weight"
        bl.smooth(o)

    mkind, mcol = STAGE_MATS[min(stage, len(STAGE_MATS) - 1)]
    if mkind == "lava":
        mat = bl.lava_material("heavy_core")
    elif mkind in ("gold", "brushed", "chrome"):
        mat = bl.textured(f"w_{stage}", mkind)
    else:
        mat = bl.material(f"w_{stage}", mcol, mkind)
    bl.assign(o, mat)
    return o


def build(P, shot, quality):
    import bpy
    from simlab.three_d import bl

    F = shot["frames"]
    stage = shot["stage"]
    n_stages = shot["total"]
    frac = stage / max(1, n_stages - 1)  # 0.0 -> 1.0
    struct = P["structure"]
    rng = random.Random(P["seed"] + stage * 997)

    bl.reset(frames=F, samples=16, quality=quality)
    dark = P["bg"].lstrip("#") < "6"
    bl.studio(P["bg"], light="dramatic" if (dark or stage == n_stages - 1) else "soft", world_strength=0.45)

    # Weight grows subtly in visual authority and mass feel
    r = 0.21 + 0.045 * frac
    weight = _build_dropper(P, stage, r, bl)

    # Build target structure & pieces with deterministic fracture trajectories
    pieces = []      # (obj, base_loc, base_rot, vel, ang_vel, break_t, flex_k)
    static_objs = []
    pier_m = bl.textured("pier", "concrete")
    top_z = 1.05
    t_hit = 0.72     # impact time (seconds)

    if struct == "glass_bridge":
        for sx in (-0.78, 0.78):
            p = bl.box(f"pier_{sx}", (0.34, 0.76, top_z), (sx, 0, top_z / 2), bevel=0.015)
            bl.assign(p, pier_m)
            static_objs.append(p)
        glass_m = bl.glass_material("bridge_glass", tint="#dff5ff", edge="#5db7e8", density=8.0)
        nx, ny = 6, 3
        span_x, span_y = 1.24, 0.66
        bw, bd, bh = span_x / nx, span_y / ny, 0.07
        for ix in range(nx):
            for iy in range(ny):
                bx = (ix - (nx - 1) / 2) * bw
                by = (iy - (ny - 1) / 2) * bd
                bz = top_z + bh / 2
                o = bl.box(f"gp_{ix}_{iy}", (bw * 0.96, bd * 0.96, bh), (bx, by, bz), bevel=0.004)
                bl.assign(o, glass_m)
                dist = math.hypot(bx, by)
                # Break threshold by stage
                breaks = (stage >= 2 and dist < 0.36) or (stage >= 3 and dist < 0.56) or stage >= 4
                ang = math.atan2(by + rng.uniform(-0.1, 0.1), bx + rng.uniform(-0.1, 0.1))
                sp = (1.1 + 3.2 * frac) * rng.uniform(0.65, 1.35)
                vx = math.cos(ang) * sp * (0.4 + dist)
                vy = math.sin(ang) * sp * (0.5 + dist)
                vz = (-0.9 - 2.4 * frac + rng.uniform(0.4, 2.2) * (1 if dist > 0.3 else -0.4))
                av = (rng.uniform(-9, 9), rng.uniform(-9, 9), rng.uniform(-9, 9))
                bt = (t_hit + dist * 0.06) if breaks else None
                pieces.append((o, (bx, by, bz), (0.0, 0.0, 0.0), (vx, vy, vz), av, bt, 1.0 - dist / 0.8))
        surface_z = top_z + bh

    elif struct == "wood_tower":
        wood_a = bl.wood_material("wood_a", "#dfb586", "#9d683b", scale=2.2, rough=0.4)
        wood_b = bl.wood_material("wood_b", "#c5905b", "#7a4a24", scale=2.2, rough=0.45)
        n_rows = 7
        bh = 0.13
        bw = 0.24
        blen = 0.78
        for row in range(n_rows):
            cz = (row + 0.5) * bh
            along_y = (row % 2 == 1)
            for j in (-1, 0, 1):
                if along_y:
                    loc = (j * (bw + 0.01), 0.0, cz)
                    sz = (bw, blen, bh * 0.96)
                else:
                    loc = (0.0, j * (bw + 0.01), cz)
                    sz = (blen, bw, bh * 0.96)
                o = bl.box(f"wt_{row}_{j}", sz, loc, bevel=0.006)
                bl.assign(o, wood_a if (row + j) % 2 == 0 else wood_b)
                top_dist = (n_rows - 1 - row)
                breaks = (stage == 2 and top_dist <= 1) or (stage == 3 and top_dist <= 4) or stage >= 4
                ang = math.atan2(loc[1] + rng.uniform(-0.25, 0.25), loc[0] + rng.uniform(-0.25, 0.25))
                sp = (1.2 + 3.8 * frac) * rng.uniform(0.7, 1.35)
                vx = math.cos(ang) * sp
                vy = math.sin(ang) * sp
                vz = rng.uniform(0.6, 2.8) * (0.4 + frac)
                av = (rng.uniform(-10, 10), rng.uniform(-10, 10), rng.uniform(-8, 8))
                bt = (t_hit + top_dist * 0.045) if breaks else None
                pieces.append((o, loc, (0.0, 0.0, 0.0), (vx, vy, vz), av, bt, 1.0 / (1 + top_dist)))
        surface_z = n_rows * bh

    elif struct == "ice_layers":
        n_lay = P.get("layers", 5)
        ice_m = bl.glass_material("ice", tint="#e8f8ff", edge="#6bc5f2", density=6.0, rough=0.06, ior=1.31)
        for sx in (-0.68, 0.68):
            p = bl.box(f"post_{sx}", (0.18, 0.68, n_lay * 0.27 + 0.1), (sx, 0, (n_lay * 0.27 + 0.1) / 2), bevel=0.01)
            bl.assign(p, pier_m)
            static_objs.append(p)
        layers_broken = [0, 1, 2, 4, n_lay][min(stage, 4)]
        for li in range(n_lay):
            lz = 0.24 + li * 0.26
            from_top = n_lay - 1 - li
            layer_breaks = from_top < layers_broken
            nx, ny = 4, 2
            bw, bd, bh = 1.12 / nx, 0.56 / ny, 0.065
            for ix in range(nx):
                for iy in range(ny):
                    bx = (ix - (nx - 1) / 2) * bw
                    by = (iy - (ny - 1) / 2) * bd
                    o = bl.box(f"ice_{li}_{ix}_{iy}", (bw * 0.96, bd * 0.96, bh), (bx, by, lz), bevel=0.005)
                    bl.assign(o, ice_m)
                    ang = math.atan2(by + rng.uniform(-0.15, 0.15), bx + rng.uniform(-0.15, 0.15))
                    sp = (1.4 + 2.8 * frac) * rng.uniform(0.7, 1.3)
                    vx = math.cos(ang) * sp
                    vy = math.sin(ang) * sp
                    vz = rng.uniform(-0.8, 1.5)
                    av = (rng.uniform(-11, 11), rng.uniform(-11, 11), rng.uniform(-11, 11))
                    bt = (t_hit + from_top * 0.11) if layer_breaks else None
                    pieces.append((o, (bx, by, lz), (0.0, 0.0, 0.0), (vx, vy, vz), av, bt, 1.0 if from_top == 0 else 0.3))
        surface_z = 0.24 + (n_lay - 1) * 0.26 + 0.032

    else:  # spring_pad
        chrome_m = bl.textured("spring_chrome", "chrome")
        pad_m = bl.material("pad_top", "#e74c3c", "glossy")
        base_p = bl.box("sp_base", (0.95, 0.95, 0.12), (0, 0, 0.06), bevel=0.012)
        bl.assign(base_p, pier_m)
        static_objs.append(base_p)
        n_coils = 6
        coil_objs = []
        for ci in range(n_coils):
            z_c = 0.18 + ci * 0.14
            bpy.ops.mesh.primitive_torus_add(major_radius=0.28, minor_radius=0.042, major_segments=48,
                                             minor_segments=16, location=(0, 0, z_c))
            c = bpy.context.active_object
            c.name = f"coil_{ci}"
            bl.smooth(c)
            bl.assign(c, chrome_m)
            coil_objs.append((c, z_c))
        pad = bl.box("sp_pad", (0.86, 0.86, 0.09), (0, 0, 1.04), bevel=0.015)
        bl.assign(pad, pad_m)
        surface_z = 1.085
        if stage >= 4:
            # Finale: spring snaps and coils burst outward!
            for idx, (c, z_c) in enumerate(coil_objs):
                ang = idx * 1.05 + 0.4
                pieces.append((c, (0.0, 0.0, z_c), (0.0, 0.0, 0.0),
                               (math.cos(ang) * 3.2, math.sin(ang) * 3.2, 1.8 + idx * 0.2),
                               (8.0, -7.0, 5.0), t_hit + 0.18, 0.0))
            pieces.append((pad, (0.0, 0.0, 1.04), (0.0, 0.0, 0.0), (0.8, -1.2, 2.4), (5.0, 7.0, 3.0), t_hit + 0.18, 0.0))

    # Impact crater ring on floor for stage 4 finale
    crater_objs = []
    if stage >= 4:
        cr_m = bl.material("crater", "#22242a", "stone", rough=0.85, vivid=False)
        for k in range(10):
            a = 2 * math.pi * k / 10 + 0.15
            cr = bl.box(f"cr_{k}", (0.28, 0.09, 0.05), (math.cos(a) * 0.36, math.sin(a) * 0.36, -0.04), bevel=0.008)
            cr.rotation_euler = (0, 0, a)
            bl.assign(cr, cr_m)
            crater_objs.append((cr, math.cos(a) * 0.36, math.sin(a) * 0.36, a))

    # Compute weight vertical trajectory z(t)
    drop_z = surface_z + r + 1.55
    hit_z = surface_z + r
    g = 9.81
    # Adjust fall acceleration so weight always hits exactly at t = t_hit
    a_fall = 2.0 * (drop_z - hit_z) / (t_hit * t_hit)

    def weight_z(t):
        if t < t_hit:
            return drop_z - 0.5 * a_fall * t * t
        tc = t - t_hit
        if struct == "spring_pad" and stage < 4:
            # Oscillating damped spring bounce! Deeper compression for heavier stages
            comp = 0.08 + 0.62 * (stage / 3.0)
            freq = 11.5 - 3.2 * (stage / 3.0)
            damp = 2.4 + 0.8 * (stage / 3.0)
            disp = -comp * math.exp(-damp * tc) * math.sin(freq * tc)
            # Launch slightly above surface on rebound for light/medium weights
            return max(r + 0.14, hit_z + disp)
        if struct == "ice_layers":
            layers_broken = [0, 1, 2, 4, P.get("layers", 5)][min(stage, 4)]
            if layers_broken == 0:
                return hit_z + abs(math.sin(tc * 9.5)) * 0.28 * math.exp(-tc * 3.5)
            target_z = max(r, surface_z - layers_broken * 0.26 + r)
            if layers_broken >= P.get("layers", 5):
                target_z = r * 0.92
            v0 = a_fall * t_hit * (0.48 + 0.42 * frac)
            z = hit_z - v0 * tc - 0.5 * g * tc * tc * 0.45
            if z <= target_z:
                t_land = max(0.05, (hit_z - target_z) / max(0.5, v0))
                tl = max(0.0, tc - t_land)
                return target_z + abs(math.sin(tl * 12)) * 0.06 * math.exp(-tl * 6)
            return z
        # glass_bridge / wood_tower / finale
        if stage == 0:
            # Light bounce
            return hit_z + abs(math.sin(tc * 10.0)) * 0.32 * math.exp(-tc * 3.2)
        if stage == 1:
            # Dents/flexes slightly and settles
            return hit_z - 0.05 * math.exp(-tc * 4.0) * math.sin(tc * 14) + abs(math.sin(tc * 8)) * 0.12 * math.exp(-tc * 4.5)
        # Punches through!
        depth = {2: 0.42, 3: surface_z - r, 4: surface_z - r * 0.9}[min(stage, 4)]
        target_z = max(r * 0.92, hit_z - depth)
        v0 = a_fall * t_hit * (0.45 + 0.5 * frac)
        z = hit_z - v0 * tc - 0.5 * g * tc * tc * 0.5
        if z <= target_z:
            t_land = max(0.05, (hit_z - target_z) / max(0.5, v0))
            tl = max(0.0, tc - t_land)
            return target_z + abs(math.sin(tl * 14)) * (0.04 if stage >= 4 else 0.08) * math.exp(-tl * 7)
        return z

    # Camera with subtle impact shake on heavy stages
    cam_base = (P["cam_side"] * 2.2, -4.3, 1.35)
    cam = bl.camera(cam_base, (0, 0, 0.95), lens=44)

    def apply(scene, *a):
        f = scene.frame_current + scene.frame_subframe - 1
        t = f / FPS
        wz = weight_z(t)
        weight.location = (0.0, 0.0, wz)
        if P["dropper"] != "anvil":
            weight.rotation_euler = (0.0, 0.0, t * (0.4 if stage < 4 else 0.9))

        # Animate spring coils when unbroken
        if struct == "spring_pad" and stage < 4:
            pad_z = min(1.04, wz - r - 0.045)
            pad.location = (0.0, 0.0, max(0.24, pad_z))
            top_c = max(0.22, pad_z - 0.05)
            for idx, (c, _) in enumerate(coil_objs):
                u = (idx + 0.5) / len(coil_objs)
                c.location = (0.0, 0.0, 0.14 + u * (top_c - 0.14))

        # Animate destructible pieces
        for (o, base, rot0, vel, av, bt, fk) in pieces:
            if bt is not None and t >= bt:
                dt = t - bt
                px = base[0] + vel[0] * dt
                py = base[1] + vel[1] * dt
                pz = base[2] + vel[2] * dt - 0.5 * g * dt * dt
                if pz < 0.04:
                    # Simple ground bounce
                    pz = 0.04 + abs(pz - 0.04) * 0.25 * math.exp(-dt * 2.5)
                    px = base[0] + vel[0] * (dt * 0.72)
                    py = base[1] + vel[1] * (dt * 0.72)
                o.location = (px, py, pz)
                o.rotation_euler = (rot0[0] + av[0] * dt, rot0[1] + av[1] * dt, rot0[2] + av[2] * dt)
            elif t >= t_hit and fk > 0:
                tc = t - t_hit
                dip = -0.05 * (0.4 + 0.8 * frac) * fk * math.exp(-tc * 6.0) * math.sin(tc * 22.0)
                o.location = (base[0], base[1], base[2] + dip)
                o.rotation_euler = rot0
            else:
                o.location = base
                o.rotation_euler = rot0

        # Pop floor crater shards on stage 4 floor smash
        if crater_objs:
            t_cr = t_hit + 0.22
            for cr, cx, cy, a in crater_objs:
                if t >= t_cr:
                    u = min(1.0, (t - t_cr) / 0.12)
                    cr.location = (cx * (0.8 + 0.35 * u), cy * (0.8 + 0.35 * u), 0.025 * u)
                    cr.rotation_euler = (0.0, -0.45 * u, a)
                else:
                    cr.location = (cx, cy, -0.15)

        # Camera shake on heavy impact
        if stage >= 2 and t >= t_hit:
            tc = t - t_hit
            amp = (0.03 + 0.09 * frac) * math.exp(-tc * 6.5)
            cam.location = (
                cam_base[0] + math.sin(tc * 55) * amp,
                cam_base[1],
                cam_base[2] + math.cos(tc * 48) * amp,
            )
        else:
            cam.location = cam_base

    bpy.app.handlers.frame_change_pre.clear()
    bpy.app.handlers.frame_change_pre.append(apply)
    apply(bpy.context.scene)

    # Physics-synced sound events
    ev = [{"t": 0.12, "kind": "whoosh", "intensity": 0.25 + 0.4 * frac}]
    if struct == "glass_bridge":
        ev.append({"t": t_hit, "kind": "glass" if stage < 2 else "shatter", "intensity": 0.4 + 0.6 * frac})
        if stage >= 2:
            ev.append({"t": t_hit + 0.04, "kind": "crack", "intensity": 0.85})
    elif struct == "wood_tower":
        ev.append({"t": t_hit, "kind": "wood" if stage < 2 else "crunch", "intensity": 0.45 + 0.55 * frac})
        if stage >= 3:
            ev.append({"t": t_hit + 0.08, "kind": "wood", "intensity": 0.8, "pan": -0.4})
            ev.append({"t": t_hit + 0.14, "kind": "wood", "intensity": 0.75, "pan": 0.4})
    elif struct == "ice_layers":
        n_brk = [0, 1, 2, 4, P.get("layers", 5)][min(stage, 4)]
        if n_brk == 0:
            ev.append({"t": t_hit, "kind": "glass", "intensity": 0.45, "pitch": 2200})
        for k in range(n_brk):
            ev.append({"t": t_hit + k * 0.11, "kind": "shatter", "intensity": 0.55 + 0.1 * k})
            ev.append({"t": t_hit + k * 0.11 + 0.02, "kind": "freeze", "intensity": 0.35})
    else:
        ev.append({"t": t_hit, "kind": "metal", "intensity": 0.45 + 0.5 * frac, "pitch": 260 - 60 * frac})
        if stage >= 4:
            ev.append({"t": t_hit + 0.18, "kind": "shatter", "intensity": 0.85})

    if stage >= 3:
        ev.append({"t": t_hit + 0.16, "kind": "boom", "intensity": 0.65 if stage == 3 else 1.0})
    else:
        ev.append({"t": t_hit, "kind": "thud", "intensity": 0.35 + 0.35 * frac})

    return {"track": [], "events": ev}
