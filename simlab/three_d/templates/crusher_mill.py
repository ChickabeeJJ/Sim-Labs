"""Crusher mill: twin counter-rotating industrial toothed steel rollers crush escalating 3D objects
(foam -> wood -> glass -> crystal -> UNBREAKABLE gold/tungsten/diamond finale that jams the gears
and shoots sparks!).

Procedural/kinematic (DIRECT = True) for crisp, fast Cycles renders across parallel CI runners.
Multiple roller profiles, material gauntlets, industrial frames, and studio lighting ensure every
video feels distinct."""
from __future__ import annotations

import math
import random
from pathlib import Path

NAME = "crusher_mill"
DIRECT = True
FPS = 30
STAGE_FRAMES = 84

FONT_BLACK = Path(__file__).resolve().parents[3] / "assets" / "fonts" / "InterDisplay-Black.otf"
FONT_BOLD = Path(__file__).resolve().parents[3] / "assets" / "fonts" / "Inter-Bold.otf"

OBJECTS = {
    "jelly_cube": ("Jelly Cube", "jelly", "#ff4d79", "cube", "squish", False),
    "foam_block": ("Foam Block", "rubber", "#ffd166", "cube", "squish", False),
    "wood_block": ("Oak Crate", "wood", "#d9a66b", "cube", "wood", False),
    "ice_cube": ("Ice Block", "ice", "#dff6ff", "cube", "shatter", False),
    "glass_orb": ("Glass Orb", "glass", "#e8fbff", "sphere", "shatter", False),
    "ceramic_orb": ("Ceramic Sphere", "ceramic", "#59c3ff", "sphere", "crack", False),
    "emerald_gem": ("Crystal Gem", "glass", "#3ee68a", "octa", "shatter", False),
    "gold_ingot": ("SOLID GOLD", "gold", "#e8b04a", "cube", "metal", True),
    "tungsten_orb": ("TUNGSTEN", "chrome", "#cfd6e0", "sphere", "metal", True),
    "diamond_gem": ("DIAMOND", "diamond", "#ccf4ff", "octa", "metal", True),
}

SOFT_TIER = ["jelly_cube", "foam_block"]
MID_TIER = ["wood_block", "ice_cube"]
HARD_TIER = ["glass_orb", "ceramic_orb", "emerald_gem"]
UNBREAKABLES = ["gold_ingot", "tungsten_orb", "diamond_gem"]
ROLLER_STYLES = ["sawtooth", "hex_gears", "spiked_drum"]
BGS = ["#1c1e26", "#23252d", "#cfd2d9", "#171920"]


def sample_params(rng):
    items = [
        str(rng.choice(SOFT_TIER)),
        str(rng.choice(MID_TIER)),
        str(rng.choice(HARD_TIER)),
        str(rng.choice(UNBREAKABLES)),
    ]
    return {
        "items": items,
        "roller_style": str(rng.choice(ROLLER_STYLES)),
        "bg": str(rng.choice(BGS)),
        "seed": int(rng.integers(1 << 30)),
        "cam_side": float(rng.uniform(-0.22, 0.22)),
    }


def fingerprint(P):
    return {"items": P["items"], "roller_style": P["roller_style"]}


def plan(P):
    items = P["items"]
    out = []
    for i, key in enumerate(items):
        name, _, _, _, _, unbreakable = OBJECTS[key]
        out.append({
            "frames": STAGE_FRAMES + (28 if unbreakable else 0),
            "label": "",
            "sub": "",
            "stage": i,
            "total": len(items),
            "item": key,
            "item_name": name,
            "unbreakable": unbreakable,
        })
    return out


def facts(P):
    names = [OBJECTS[k][0] for k in P["items"]]
    return {
        "items": names,
        "stages": names,
        "roller_style": P["roller_style"],
        "finale": names[-1],
        "topic": "shredder vs materials",
    }


def hud(P, shot, t):
    return []


def overlay(img, P, shot, t):
    """Minimalist studio-grade Shorts HUD via hud_ui."""
    from simlab.three_d import hud_ui

    dark = P["bg"].lstrip("#") < "6"
    name = shot["item_name"]
    unb = shot["unbreakable"]
    accent = (245, 184, 46) if unb else (56, 189, 248)
    style_lbl = P.get("roller_style", "sawtooth").replace("_", " ").upper()

    hud_ui.draw_studio_header(
        img,
        eyebrow="SHREDDER VS EVERYTHING",
        title=name,
        meta_text=f"TEST {shot['stage'] + 1} OF {shot['total']}  ·  {style_lbl}",
        accent=accent,
        light_text=dark,
        step=shot["stage"],
        total=shot["total"],
        y_top=160,
        title_size=86,
    )

    t_res = 1.65 if not unb else 2.25
    if t >= t_res:
        vtxt = "JAMMED THE MILL" if unb else "SHREDDED"
        vcol = (245, 184, 46) if unb else (244, 63, 62)
        pop = min(1.0, (t - t_res) / 0.18)
        hud_ui.draw_verdict_toast(img, vtxt, accent=vcol, pop=pop, dark_bg=True, y=1588)

    hud_ui.draw_watermark(img, "@Sim-labz", light_text=dark, y=1726)
    return img


def _make_roller(name, x, z, style, mat_body, mat_tooth, bl):
    import bpy
    root = bpy.data.objects.new(name, None)
    root.location = (x, 0.0, z)
    bpy.context.scene.collection.objects.link(root)

    bpy.ops.mesh.primitive_cylinder_add(radius=0.31, depth=1.1, vertices=48, location=(0, 0, 0))
    core = bpy.context.active_object
    core.rotation_euler = (math.pi / 2, 0, 0)
    bl.smooth(core)
    bl.assign(core, mat_body)
    core.parent = root

    n_teeth = {"sawtooth": 10, "hex_gears": 8, "spiked_drum": 12}[style]
    for ring_y in (-0.36, -0.12, 0.12, 0.36):
        off = 0.25 if (int(round((ring_y + 0.36) / 0.24)) % 2 == 1) else 0.0
        for k in range(n_teeth):
            a = 2 * math.pi * k / n_teeth + off
            r_t = 0.34
            if style == "spiked_drum":
                bpy.ops.mesh.primitive_cone_add(radius1=0.055, radius2=0.01, depth=0.14, vertices=8,
                                                location=(r_t * math.cos(a), ring_y, r_t * math.sin(a)))
                th = bpy.context.active_object
                th.rotation_euler = (0, math.pi / 2 - a, 0)
            else:
                sz = (0.12, 0.16, 0.085) if style == "sawtooth" else (0.11, 0.18, 0.11)
                th = bl.box(f"{name}_t_{ring_y}_{k}", sz, (r_t * math.cos(a), ring_y, r_t * math.sin(a)), bevel=0.006)
                th.rotation_euler = (0, -a, 0)
            bl.assign(th, mat_tooth)
            th.parent = root
    return root


def _item_material(mkind, col, bl):
    if mkind == "wood":
        return bl.wood_material("it_wood", col, "#8a5228", scale=2.5, rough=0.45)
    if mkind == "ice":
        return bl.glass_material("it_ice", tint="#e8f9ff", edge="#75ccf5", density=5.0, rough=0.08, ior=1.31)
    if mkind == "diamond":
        return bl.glass_material("it_diam", tint="#f2fcff", edge="#8ce8ff", density=1.8, rough=0.0, ior=2.4)
    if mkind == "glass":
        return bl.glass_material("it_glass", tint=col, edge=col, density=12.0, rough=0.02, ior=1.52)
    if mkind in ("gold", "chrome", "brushed"):
        return bl.textured(f"it_{mkind}", mkind)
    return bl.material(f"it_{mkind}", col, mkind)


def build(P, shot, quality):
    import bpy
    from simlab.three_d import bl

    F = shot["frames"]
    stage = shot["stage"]
    key = shot["item"]
    _, mkind, mcol, shape, sound, unbreakable = OBJECTS[key]
    rng = random.Random(P["seed"] + stage * 1301)

    bl.reset(frames=F, samples=16, quality=quality)
    dark = P["bg"].lstrip("#") < "6"
    bl.studio(P["bg"], light="dramatic" if dark else "soft", world_strength=0.45)

    # Industrial frame + twin rollers
    z_roll = 1.05
    x_roll = 0.435
    steel_m = bl.textured("steel_body", "brushed", color="#8c929c")
    tooth_m = bl.textured("steel_tooth", "chrome")
    frame_m = bl.material("frame_m", "#252830", "metal", rough=0.35, vivid=False)
    hazard_m = bl.material("hazard_m", "#f2b705", "plastic", rough=0.35)

    left_r = _make_roller("roll_L", -x_roll, z_roll, P["roller_style"], steel_m, tooth_m, bl)
    right_r = _make_roller("roll_R", x_roll, z_roll, P["roller_style"], steel_m, tooth_m, bl)

    # Hopper side walls + hazard trim
    for sx in (-0.98, 0.98):
        wall = bl.box(f"wall_{sx}", (0.14, 1.24, 1.25), (sx, 0, z_roll + 0.12), bevel=0.012)
        bl.assign(wall, frame_m)
        trim = bl.box(f"trim_{sx}", (0.16, 1.26, 0.08), (sx, 0, z_roll + 0.74), bevel=0.008)
        bl.assign(trim, hazard_m)
    back_w = bl.box("back_w", (2.05, 0.1, 1.25), (0, 0.62, z_roll + 0.12), bevel=0.01)
    bl.assign(back_w, frame_m)

    # Subject object
    imat = _item_material(mkind, mcol, bl)
    if shape == "sphere":
        bpy.ops.mesh.primitive_uv_sphere_add(radius=0.29, segments=40, ring_count=24, location=(0, 0, 2.3))
        subj = bpy.context.active_object
        bl.smooth(subj)
    elif shape == "octa":
        bpy.ops.mesh.primitive_ico_sphere_add(radius=0.31, subdivisions=1, location=(0, 0, 2.3))
        subj = bpy.context.active_object
    else:
        subj = bl.box("subj", (0.50, 0.50, 0.50), (0, 0, 2.3), bevel=0.025)
    subj.name = "subject"
    bl.assign(subj, imat)

    # Pre-built debris pieces (shredded chunks raining out the bottom) OR glowing sparks for unbreakable finale
    n_frags = 32 if not unbreakable else 24
    frags = []
    spark_m = bl.material("spark_m", "#ffaa22", "emission", vivid=False)
    bl._inp(spark_m.node_tree.nodes.get("Principled BSDF"), "Emission Strength", 16.0)
    for k in range(n_frags):
        if unbreakable:
            bpy.ops.mesh.primitive_ico_sphere_add(radius=rng.uniform(0.015, 0.032), subdivisions=1, location=(0, 0, -20))
            fr = bpy.context.active_object
            bl.assign(fr, spark_m)
        else:
            sz = rng.uniform(0.06, 0.13)
            if shape == "sphere" and mkind in ("jelly", "rubber"):
                bpy.ops.mesh.primitive_uv_sphere_add(radius=sz * 0.65, segments=14, ring_count=10, location=(0, 0, -20))
                fr = bpy.context.active_object
                bl.smooth(fr)
            else:
                fr = bl.box(f"fr_{k}", (sz, sz * rng.uniform(0.6, 1.3), sz * rng.uniform(0.5, 1.1)), (0, 0, -20), bevel=0.005)
            bl.assign(fr, imat)
        t_rel = (0.88 + (k / n_frags) * 0.72) if not unbreakable else (0.95 + (k / n_frags) * 1.15)
        vx = rng.uniform(-0.8, 0.8) if not unbreakable else rng.uniform(-2.6, 2.6)
        vy = rng.uniform(-0.45, 0.45) if not unbreakable else rng.uniform(-1.5, 1.5)
        vz = rng.uniform(-1.6, -0.3) if not unbreakable else rng.uniform(1.2, 3.6)
        av = (rng.uniform(-12, 12), rng.uniform(-12, 12), rng.uniform(-12, 12))
        frags.append((fr, t_rel, (vx, vy, vz), av, rng.uniform(-0.18, 0.18)))

    cam_base = (P["cam_side"] * 2.0, -4.35, 1.25)
    cam = bl.camera(cam_base, (0, 0, 1.0), lens=46)
    g = 9.81
    t_nip = 0.78

    def apply(scene, *a):
        f = scene.frame_current + scene.frame_subframe - 1
        t = f / FPS

        # Roller angular motion
        if not unbreakable:
            ang = t * 4.4
        else:
            if t < t_nip + 0.12:
                ang = t * 4.4
            elif t < 2.25:
                # Straining and juddering against the unbreakable object!
                tc = t - (t_nip + 0.12)
                ang = (t_nip + 0.12) * 4.4 + 0.08 * math.sin(tc * 48) + 0.12 * min(1.0, tc)
            else:
                # Rollers violently kick backward!
                tc = t - 2.25
                ang = (t_nip + 0.12) * 4.4 + 0.12 - tc * 5.2

        left_r.rotation_euler = (0.0, ang, 0.0)
        right_r.rotation_euler = (0.0, -ang, 0.0)

        # Subject animation
        if not unbreakable:
            if t < t_nip:
                u = t / t_nip
                z = 2.32 - (2.32 - (z_roll + 0.34)) * (u * u)
                subj.location = (0.0, 0.0, z)
                subj.scale = (1.0, 1.0, 1.0)
                subj.rotation_euler = (t * 0.6, t * 0.9, 0.0)
            elif t < 1.62:
                u = (t - t_nip) / (1.62 - t_nip)
                # Pulled downward into the nip, violently squeezed thin, shuddering
                shud = 0.035 * math.sin(t * 62)
                subj.location = (shud, 0.0, z_roll + 0.34 - u * 0.56)
                sx = max(0.08, 1.0 - 0.85 * u)
                sz = max(0.05, 1.0 - 0.90 * u ** 1.4)
                sy = 1.0 + 0.35 * math.sin(u * math.pi)
                subj.scale = (sx, sy, sz)
                subj.rotation_euler = (shud * 3, u * 1.4, shud * 2)
            else:
                subj.location = (0.0, 0.0, -20.0)
        else:
            if t < t_nip:
                u = t / t_nip
                z = 2.32 - (2.32 - (z_roll + 0.34)) * (u * u)
                subj.location = (0.0, 0.0, z)
                subj.scale = (1.0, 1.0, 1.0)
            elif t < 2.25:
                # Wedged solidly, shaking under massive torque!
                tc = t - t_nip
                subj.location = (0.025 * math.sin(tc * 58), 0.0, z_roll + 0.28 + 0.015 * math.cos(tc * 50))
                subj.rotation_euler = (0.0, 0.08 * math.sin(tc * 44), 0.0)
            else:
                # Pops cleanly upward out of the jammed rollers unscratched!
                tc = t - 2.25
                z = z_roll + 0.28 + 3.2 * tc - 0.5 * g * tc * tc
                z = max(z_roll + 0.38, z)
                subj.location = (0.0, 0.0, z)
                subj.rotation_euler = (0.0, tc * 3.2, tc * 1.4)

        # Debris chunks / sparks
        for (fr, tr, vel, av, ox) in frags:
            if t < tr:
                fr.location = (0.0, 0.0, -20.0)
                continue
            dt = t - tr
            if unbreakable:
                if dt > 0.45:
                    fr.location = (0.0, 0.0, -20.0)
                    continue
                fr.location = (ox + vel[0] * dt, vel[1] * dt, z_roll + 0.25 + vel[2] * dt - 0.5 * g * dt * dt)
            else:
                px = ox + vel[0] * dt
                py = vel[1] * dt
                pz = z_roll - 0.28 + vel[2] * dt - 0.5 * g * dt * dt
                if pz < 0.05:
                    pz = 0.05 + abs(pz - 0.05) * 0.18 * math.exp(-dt * 3.0)
                    px = ox + vel[0] * dt * 0.65
                    py = vel[1] * dt * 0.65
                fr.location = (px, py, pz)
                fr.rotation_euler = (av[0] * dt, av[1] * dt, av[2] * dt)

        # Camera vibration during high-torque strain
        if unbreakable and t_nip < t < 2.45:
            amp = 0.045 * (1.0 if t < 2.25 else math.exp(-(t - 2.25) * 8.0))
            cam.location = (cam_base[0] + math.sin(t * 64) * amp, cam_base[1], cam_base[2] + math.cos(t * 58) * amp)
        else:
            cam.location = cam_base

    bpy.app.handlers.frame_change_pre.clear()
    bpy.app.handlers.frame_change_pre.append(apply)
    apply(bpy.context.scene)

    ev = [
        {"t": 0.05, "kind": "hydraulic", "intensity": 0.42},
        {"t": 0.95, "kind": "hydraulic", "intensity": 0.42},
        {"t": t_nip, "kind": "glass_crash" if sound == "shatter" else ("wood_crash" if sound == "wood" else sound), "intensity": 0.92},
    ]
    if not unbreakable:
        for k in range(5):
            ev.append({"t": t_nip + 0.14 * (k + 1), "kind": "crunch" if sound != "squish" else "squish",
                       "intensity": 0.72, "pan": (-0.35 if k % 2 else 0.35)})
        if sound in ("shatter", "crack"):
            ev.append({"t": t_nip + 0.25, "kind": "glass_crash", "intensity": 0.90})
        elif sound == "wood":
            ev.append({"t": t_nip + 0.28, "kind": "wood_crash", "intensity": 0.85})
    else:
        for k in range(4):
            ev.append({"t": t_nip + 0.25 * (k + 1), "kind": "metal_clang", "intensity": 0.80, "pitch": 360 + k * 70})
            ev.append({"t": t_nip + 0.25 * (k + 1) + 0.05, "kind": "zap", "intensity": 0.55})
        ev.append({"t": 2.25, "kind": "sub_boom", "intensity": 1.0, "pitch": 42})
        ev.append({"t": 2.28, "kind": "metal_clang", "intensity": 0.98, "pitch": 220})

    return {"track": [], "events": ev}
