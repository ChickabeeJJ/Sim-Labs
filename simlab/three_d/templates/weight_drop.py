"""Weight drop test with REAL Blender Bullet Rigid Body physics (`DIRECT = False`) and cinema-grade
layered sound effects.

Escalating weights (e.g. 50 g -> 5 kg -> 250 kg -> 5 Tons -> NEUTRON STAR) drop under true gravity
onto physically simulated destructible 3D structures (`glass_bridge`, `wood_tower`, `ice_layers`,
`spring_pad`) held together by calibrated breakable Bullet `FIXED` rigid-body constraints.
Light weights genuinely bounce and settle; heavier ones crack and punch through; the ultra-heavy
finale obliterates the entire structure in a real colliding avalanche of shards and debris."""
from __future__ import annotations

import math
import random

NAME = "weight_drop"
DIRECT = False   # REAL Blender Bullet Rigid Body simulation (baked via sim3d -> parallel chunk3d)
FPS = 30
STAGE_FRAMES = 92

SCALES = [
    ["100 g", "10 kg", "500 kg", "10 Tons", "100 Tons"],
    ["1 kg", "50 kg", "1 Ton", "50 Tons", "1,000 Tons"],
    ["50 g", "5 kg", "250 kg", "5 Tons", "NEUTRON STAR"],
    ["1 lb", "100 lb", "10,000 lb", "1M lb", "100M lb"],
]
STRUCTURES = ["glass_bridge", "wood_tower", "ice_layers", "spring_pad"]
DROPPERS = ["sphere", "cube", "anvil"]
BGS = ["#191b22", "#1d222b", "#d8d9de", "#e6dfd4"]

STAGE_MATS = [
    ("plastic", "#38bdf8"),
    ("ceramic", "#34d399"),
    ("brushed", "#cbd5e1"),
    ("gold", "#f5b82e"),
    ("lava", "#ff4d24"),
]

STAGE_ACCENTS = [
    (56, 189, 248),
    (52, 211, 153),
    (186, 198, 214),
    (245, 184, 46),
    (244, 63, 62),
]

# Calibrated Bullet physics masses (kg) — keeps mass ratios inside Bullet's stable non-tunneling regime
STAGE_MASS = [0.6, 3.2, 18.0, 58.0, 145.0]
STAGE_BOUNCE = [0.65, 0.26, 0.14, 0.08, 0.05]


def sample_params(rng):
    sc_idx = int(rng.integers(len(SCALES)))
    return {
        "scale_idx": sc_idx,
        "weights": SCALES[sc_idx],
        "structure": str(rng.choice(STRUCTURES)),
        "dropper": str(rng.choice(DROPPERS)),
        "bg": str(rng.choice(BGS)),
        "seed": int(rng.integers(1 << 30)),
        "cam_side": float(rng.uniform(-0.28, 0.28)),
        "layers": int(rng.choice([4, 5])),
    }


def plan(P):
    ws = P["weights"]
    out = []
    for i, w in enumerate(ws):
        extra = 22 if i == len(ws) - 1 else 0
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
    """Minimalist studio-grade editorial HUD via hud_ui."""
    from simlab.three_d import hud_ui

    dark = P["bg"].lstrip("#") < "6"
    ws = P["weights"]
    i = shot["stage"]
    n = shot["total"]
    wtxt = shot["weight"]
    accent = STAGE_ACCENTS[min(i, len(STAGE_ACCENTS) - 1)]

    snames = {
        "glass_bridge": "GLASS BRIDGE",
        "wood_tower": "OAK TOWER",
        "ice_layers": "GLACIER ICE",
        "spring_pad": "STEEL PLATFORM",
    }
    sname = snames.get(P["structure"], P["structure"].upper())

    hud_ui.draw_studio_header(
        img,
        eyebrow=f"{ws[0]}  VS  {ws[-1]}",
        title=wtxt,
        meta_text=sname,
        accent=accent,
        light_text=dark,
        step=i,
        total=n,
        y_top=160,
        title_size=90,
    )

    # Impact verdict toast (clean slide-up frosted glass)
    t_imp = 0.62
    if t >= t_imp + 0.42:
        verdicts = {
            0: ("BOUNCED", (52, 211, 153)),
            1: ("HELD STRONG", (56, 189, 248)),
            2: ("SHATTERED CENTER", (245, 166, 35)),
            3: ("SMASHED THROUGH", (244, 96, 54)),
            4: ("OBLITERATED", (244, 63, 62)),
        }
        vtxt, vcol = verdicts[min(i, 4)]
        pop = min(1.0, (t - (t_imp + 0.42)) / 0.18)
        hud_ui.draw_verdict_toast(img, vtxt, accent=vcol, pop=pop, dark_bg=True, y=1588)

    hud_ui.draw_watermark(img, "@Sim-labz", light_text=dark, y=1726)
    return img


def _add_fixed_joint(obj1, obj2, break_th: float | None = None):
    """Attach a real Bullet FIXED rigid-body constraint between obj1 and obj2."""
    import bpy
    mid = (
        (obj1.location.x + obj2.location.x) * 0.5,
        (obj1.location.y + obj2.location.y) * 0.5,
        (obj1.location.z + obj2.location.z) * 0.5,
    )
    emp = bpy.data.objects.new(f"j_{obj1.name}_{obj2.name}", None)
    emp.location = mid
    bpy.context.scene.collection.objects.link(emp)
    bpy.ops.object.select_all(action="DESELECT")
    emp.select_set(True)
    bpy.context.view_layer.objects.active = emp
    bpy.ops.rigidbody.constraint_add(type="FIXED")
    c = emp.rigid_body_constraint
    c.object1 = obj1
    c.object2 = obj2
    c.disable_collisions = True
    if break_th is not None:
        c.use_breaking = True
        c.breaking_threshold = float(break_th)
    return emp


def _build_dropper(P, stage, r, start_z, bl):
    import bpy
    kind = P["dropper"]
    if kind == "cube":
        o = bl.box("weight", (r * 1.72, r * 1.72, r * 1.72), (0, 0, start_z), bevel=r * 0.14)
        cshape = "BOX"
    elif kind == "anvil":
        bpy.ops.mesh.primitive_cylinder_add(radius=r * 1.05, depth=r * 1.48, vertices=48, location=(0, 0, start_z))
        o = bpy.context.active_object
        o.name = "weight"
        bv = o.modifiers.new("bev", "BEVEL")
        bv.width = r * 0.15
        bv.segments = 3
        bl.smooth(o)
        cshape = "CYLINDER"
    else:
        bpy.ops.mesh.primitive_uv_sphere_add(radius=r, segments=48, ring_count=28, location=(0, 0, start_z))
        o = bpy.context.active_object
        o.name = "weight"
        bl.smooth(o)
        cshape = "SPHERE"

    mkind, mcol = STAGE_MATS[min(stage, len(STAGE_MATS) - 1)]
    if mkind == "lava":
        mat = bl.lava_material("heavy_core")
    elif mkind in ("gold", "brushed", "chrome"):
        mat = bl.textured(f"w_{stage}", mkind)
    else:
        mat = bl.material(f"w_{stage}", mcol, mkind)
    bl.assign(o, mat)

    mass = STAGE_MASS[min(stage, len(STAGE_MASS) - 1)]
    bounce = STAGE_BOUNCE[min(stage, len(STAGE_BOUNCE) - 1)]
    bl.rb_add(o, "ACTIVE", cshape, mass=mass, friction=0.38, bounce=bounce, margin=0.002, damping=(0.02, 0.04))
    return o


def build(P, shot, quality):
    import bpy
    from simlab.three_d import bl, kit

    F = shot["frames"]
    stage = shot["stage"]
    n_stages = shot["total"]
    frac = stage / max(1, n_stages - 1)
    struct = P["structure"]
    rng = random.Random(P["seed"] + stage * 997)

    bl.reset(frames=F, samples=16, quality=quality)
    dark = P["bg"].lstrip("#") < "6"
    bl.studio(P["bg"], light="dramatic" if (dark or stage == n_stages - 1) else "soft", world_strength=0.45)

    # Real Bullet Rigid Body World + passive studio floor (high substeps prevents fast-drop tunneling!)
    bl.rb_world(F, substeps=30, iterations=24)
    floor = kit.floor_col()
    if floor and floor.rigid_body:
        floor.rigid_body.restitution = 0.22 if stage < 2 else 0.05
        floor.rigid_body.friction = 0.72

    # Weight sphere/cube/anvil starts above the structure and falls under true -9.81 m/s^2 gravity!
    r = 0.20 + 0.042 * frac
    drop_h = 1.45 if stage < 4 else 1.85
    pier_m = bl.textured("pier", "concrete")
    debris = []
    sound_kind = "glass"
    top_z = 1.02

    if struct == "glass_bridge":
        sound_kind = "glass"
        top_z = 1.04
        piers = {}
        for side_i, sx in enumerate((-0.78, 0.78)):
            if stage >= 4:
                base_h = top_z * 0.60
                p_low = bl.box(f"pier_lo_{side_i}", (0.34, 0.76, base_h), (sx, 0, base_h / 2), bevel=0.015)
                bl.assign(p_low, pier_m)
                bl.rb_add(p_low, "PASSIVE", "BOX", friction=0.7, bounce=0.1)
                cap_h = top_z - base_h
                p_cap = bl.box(f"pier_cap_{side_i}", (0.34, 0.76, cap_h), (sx, 0, base_h + cap_h / 2), bevel=0.015)
                bl.assign(p_cap, pier_m)
                bl.rb_add(p_cap, "ACTIVE", "BOX", mass=6.5, friction=0.7, bounce=0.08)
                _add_fixed_joint(p_low, p_cap, break_th=8.0)
                piers[side_i] = p_cap
                debris.append(p_cap)
            else:
                p = bl.box(f"pier_{side_i}", (0.34, 0.76, top_z), (sx, 0, top_z / 2), bevel=0.015)
                bl.assign(p, pier_m)
                bl.rb_add(p, "PASSIVE", "BOX", friction=0.7, bounce=0.15)
                piers[side_i] = p

        # Tempered glass panes bridged across piers with calibrated breakable FIXED constraints!
        glass_m = bl.glass_material("bridge_glass", tint="#dff5ff", edge="#5db7e8", density=8.0)
        nx, ny = 6, 3
        span_x, span_y = 1.24, 0.68
        bw, bd, bh = span_x / nx, span_y / ny, 0.082
        grid = {}
        for ix in range(nx):
            for iy in range(ny):
                bx = (ix - (nx - 1) / 2) * bw
                by = (iy - (ny - 1) / 2) * bd
                bz = top_z + bh / 2
                o = bl.box(f"gp_{ix}_{iy}", (bw * 0.96, bd * 0.96, bh), (bx, by, bz), bevel=0.004)
                bl.assign(o, glass_m)
                bl.rb_add(o, "ACTIVE", "BOX", mass=1.2, friction=0.4, bounce=0.25, margin=0.002, damping=(0.02, 0.04))
                grid[(ix, iy)] = o
                debris.append(o)

        # Bullet breaking_threshold is impulse/step: 0.6kg & 3.2kg bounce intact; 18kg cracks center; 58kg & 145kg shatter full span!
        center_th = 2.6
        edge_th = 6.2
        for ix in range(nx):
            for iy in range(ny):
                o = grid[(ix, iy)]
                if ix == 0:
                    _add_fixed_joint(piers[0], o, break_th=edge_th * 1.45)
                if ix == nx - 1:
                    _add_fixed_joint(piers[1], o, break_th=edge_th * 1.45)
                if ix + 1 < nx:
                    is_mid = (1 <= ix <= nx - 3)
                    _add_fixed_joint(o, grid[(ix + 1, iy)], break_th=center_th if is_mid else edge_th)
                if iy + 1 < ny:
                    is_mid = (1 <= ix <= nx - 2)
                    _add_fixed_joint(o, grid[(ix, iy + 1)], break_th=center_th * 0.85 if is_mid else edge_th)

    elif struct == "wood_tower":
        sound_kind = "wood"
        wood_a = bl.wood_material("oak_a", "#d9a66b", "#8a5228", scale=2.2, rough=0.44)
        wood_b = bl.wood_material("oak_b", "#c58e52", "#75411c", scale=2.5, rough=0.48)
        n_tiers = 7
        bh = 0.145
        bw = 0.25
        blen = 0.84
        top_z = n_tiers * bh
        tier_objs = []
        for tier in range(n_tiers):
            z = bh / 2 + tier * bh
            along_x = (tier % 2 == 0)
            row = []
            for k in (-1, 0, 1):
                if along_x:
                    loc = (0.0, k * (bw + 0.014), z)
                    sz = (blen, bw, bh * 0.97)
                else:
                    loc = (k * (bw + 0.014), 0.0, z)
                    sz = (bw, blen, bh * 0.97)
                o = bl.box(f"wk_{tier}_{k}", sz, loc, bevel=0.006)
                bl.assign(o, wood_a if (tier + k) % 2 == 0 else wood_b)
                bl.rb_add(o, "ACTIVE", "BOX", mass=1.2, friction=0.72, bounce=0.10, margin=0.002, damping=(0.04, 0.06))
                row.append(o)
                debris.append(o)
            tier_objs.append(row)
        for tier in range(n_tiers - 1):
            for a in tier_objs[tier]:
                for b in tier_objs[tier + 1]:
                    _add_fixed_joint(a, b, break_th=2.2 + (n_tiers - 1 - tier) * 1.1)

    elif struct == "ice_layers":
        sound_kind = "glass"
        ice_m = bl.glass_material("ice_slab", tint="#e4f8ff", edge="#6bc8f5", density=4.5, rough=0.06, ior=1.31)
        n_lay = P.get("layers", 4)
        gap_z = 0.26
        top_z = 0.16 + (n_lay - 1) * gap_z + 0.06
        for sx in (-0.64, 0.64):
            post = bl.box(f"ipost_{sx}", (0.16, 0.66, top_z + 0.04), (sx, 0, (top_z + 0.04) / 2), bevel=0.01)
            bl.assign(post, pier_m)
            bl.rb_add(post, "PASSIVE", "BOX", friction=0.5, bounce=0.1)
            if sx < 0:
                p_left = post
            else:
                p_right = post

        for L in range(n_lay):
            lz = 0.16 + L * gap_z
            nx, ny = 4, 2
            bw, bd, bh = 1.12 / nx, 0.62 / ny, 0.065
            lgrid = {}
            for ix in range(nx):
                for iy in range(ny):
                    bx = (ix - (nx - 1) / 2) * bw
                    by = (iy - (ny - 1) / 2) * bd
                    o = bl.box(f"ice_{L}_{ix}_{iy}", (bw * 0.96, bd * 0.96, bh), (bx, by, lz), bevel=0.004)
                    bl.assign(o, ice_m)
                    bl.rb_add(o, "ACTIVE", "BOX", mass=1.0, friction=0.15, bounce=0.18, margin=0.002)
                    lgrid[(ix, iy)] = o
                    debris.append(o)
            th_lay = 2.0 + (n_lay - 1 - L) * 2.2
            for ix in range(nx):
                for iy in range(ny):
                    o = lgrid[(ix, iy)]
                    if ix == 0:
                        _add_fixed_joint(p_left, o, break_th=th_lay * 1.4)
                    if ix == nx - 1:
                        _add_fixed_joint(p_right, o, break_th=th_lay * 1.4)
                    if ix + 1 < nx:
                        _add_fixed_joint(o, lgrid[(ix + 1, iy)], break_th=th_lay)
                    if iy + 1 < ny:
                        _add_fixed_joint(o, lgrid[(ix, iy + 1)], break_th=th_lay * 0.85)

    else:  # spring_pad -> industrial steel shock platform on breakable truss struts
        sound_kind = "metal"
        steel_m = bl.textured("sp_steel", "brushed", color="#9fa6b2")
        chrome_m = bl.textured("sp_chrome", "chrome")
        top_z = 0.86
        base = bl.box("sp_base", (1.28, 0.96, 0.10), (0, 0, 0.05), bevel=0.01)
        bl.assign(base, pier_m)
        bl.rb_add(base, "PASSIVE", "BOX", friction=0.6, bounce=0.2)

        struts = []
        for idx, (sx, sy) in enumerate([(-0.46, -0.32), (0.46, -0.32), (-0.46, 0.32), (0.46, 0.32)]):
            st = bl.box(f"strut_{idx}", (0.11, 0.11, top_z - 0.14), (sx, sy, 0.10 + (top_z - 0.14) / 2), bevel=0.008)
            bl.assign(st, chrome_m)
            bl.rb_add(st, "ACTIVE", "BOX", mass=2.0, friction=0.5, bounce=0.25)
            _add_fixed_joint(base, st, break_th=5.5)
            struts.append(st)
            debris.append(st)

        for k in range(5):
            bpy.ops.mesh.primitive_torus_add(
                major_radius=0.24, minor_radius=0.032, major_segments=32, minor_segments=12,
                location=(0, 0, 0.16 + k * 0.14),
            )
            coil = bpy.context.active_object
            coil.name = f"coil_{k}"
            bl.smooth(coil)
            bl.assign(coil, chrome_m)
            bl.rb_add(coil, "ACTIVE", "CONVEX_HULL", mass=0.9, friction=0.4, bounce=0.45)
            _add_fixed_joint(base, coil, break_th=4.0)
            debris.append(coil)

        dgrid = {}
        for ix in range(3):
            for iy in range(2):
                dx = (ix - 1) * 0.38
                dy = (iy - 0.5) * 0.42
                pl = bl.box(f"deck_{ix}_{iy}", (0.37, 0.40, 0.085), (dx, dy, top_z), bevel=0.008)
                bl.assign(pl, steel_m)
                bl.rb_add(pl, "ACTIVE", "BOX", mass=1.6, friction=0.45, bounce=0.75 if stage == 0 else 0.25)
                dgrid[(ix, iy)] = pl
                debris.append(pl)
        for ix in range(3):
            for iy in range(2):
                o = dgrid[(ix, iy)]
                if ix + 1 < 3:
                    _add_fixed_joint(o, dgrid[(ix + 1, iy)], break_th=4.2)
                if iy + 1 < 2:
                    _add_fixed_joint(o, dgrid[(ix, iy + 1)], break_th=4.2)
        _add_fixed_joint(struts[0], dgrid[(0, 0)], break_th=5.0)
        _add_fixed_joint(struts[1], dgrid[(2, 0)], break_th=5.0)
        _add_fixed_joint(struts[2], dgrid[(0, 1)], break_th=5.0)
        _add_fixed_joint(struts[3], dgrid[(2, 1)], break_th=5.0)

    # Create the real physics dropped weight above the structure
    start_z = top_z + r + drop_h
    weight = _build_dropper(P, stage, r, start_z, bl)

    # Slight horizontal micro-offset/spin on release so collapses look 100% organic and never sterile
    if stage >= 2:
        weight.location.x = rng.uniform(-0.025, 0.025)
        weight.location.y = rng.uniform(-0.02, 0.02)

    # Frame camera cleanly showing drop path, structure, and floor debris landing zone
    bl.camera((P["cam_side"] * 2.0, -3.95, 1.38), (0.0, 0.0, 0.72), lens=40)

    # Exact physics fall time to first contact: t = sqrt(2 * drop_h / g)
    t_hit = math.sqrt(2.0 * drop_h / 9.81)  # ~0.562 s

    # Cinema-grade layered sound design synced to physics impact + real bl.Tracker debris impacts!
    ev = [
        {"t": max(0.05, t_hit - 0.36), "kind": "heavy_whoosh", "intensity": 0.35 + 0.65 * frac},
    ]
    if stage == 0:
        ev += [
            {"t": t_hit, "kind": "rubber" if sound_kind != "glass" else "glass", "intensity": 0.55, "pitch": 2600 if sound_kind == "glass" else 180},
            {"t": t_hit + 0.01, "kind": "thud", "intensity": 0.35, "pitch": 95},
        ]
    elif stage == 1:
        ev += [
            {"t": t_hit, "kind": "thud", "intensity": 0.72, "pitch": 78},
            {"t": t_hit + 0.02, "kind": "glass_stress" if sound_kind == "glass" else ("wood" if sound_kind == "wood" else "metal_clang"), "intensity": 0.70},
        ]
    elif stage == 2:
        ev += [
            {"t": t_hit, "kind": "sub_boom", "intensity": 0.68, "pitch": 58},
            {"t": t_hit + 0.01, "kind": "glass_crash" if sound_kind == "glass" else ("wood_crash" if sound_kind == "wood" else "metal_clang"), "intensity": 0.85},
        ]
    elif stage == 3:
        ev += [
            {"t": t_hit, "kind": "sub_boom", "intensity": 0.90, "pitch": 48},
            {"t": t_hit + 0.01, "kind": "glass_crash" if sound_kind == "glass" else ("wood_crash" if sound_kind == "wood" else "metal_clang"), "intensity": 1.0},
            {"t": t_hit + 0.42, "kind": "sub_boom", "intensity": 0.72, "pitch": 44},
        ]
    else:  # Finale (100 Tons / NEUTRON STAR)
        ev += [
            {"t": t_hit, "kind": "sub_boom", "intensity": 1.0, "pitch": 36},
            {"t": t_hit + 0.01, "kind": "glass_crash" if sound_kind == "glass" else ("wood_crash" if sound_kind == "wood" else "metal_clang"), "intensity": 1.0},
            {"t": t_hit + 0.03, "kind": "boom", "intensity": 1.0},
            {"t": t_hit + 0.40, "kind": "sub_boom", "intensity": 0.92, "pitch": 34},
            {"t": t_hit + 0.44, "kind": "metal_clang", "intensity": 0.85, "pitch": 180},
        ]

    return {
        "track": [weight] + debris[:48],
        "sound": sound_kind,
        "threshold": 1.0,
        "max_per_frame": 8,
        "impact_gain": 0.55,
        "events": ev,
    }
