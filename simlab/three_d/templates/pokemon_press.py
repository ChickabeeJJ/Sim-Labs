"""Pokémon vs Hydraulic Press (3D Blender animated series — ALL 1,025 Pokémon via real imported 3D models).

Inspired by the 17M–21M-view 3DCG Pokémon vs Hydraulic Press Shorts (Kawaken 3DCG):
- Imports real 3D `.glb` Pokémon models from `Pokemon-3D-api/assets` (971+ verified 3D GLB models
  across Gen 1–9 + 56 Mega Evolutions, with official PokeAPI metadata for all 1,025 Pokémon).
- Ultra-clean studio-lit Cycles scene: matte slate-blue / studio backdrop, heavy machined
  brushed-steel cylindrical hydraulic piston descending onto a matching circular steel anvil.
- Every Pokémon automatically uses a lore-accurate signature ability based on its species or
  official PokeAPI type & stats (Dig, Transform into counter-press, Self-Destruct/Explosion,
  Phantom Force phase-through, Thunderbolt, Inflate bounce, Flamethrower melting the steel red-hot,
  Ice Beam flash-freezing the piston into glacier crystals, Hydro Pump water cannon, Magnet Rise,
  Teleport onto the top rim of the piston, Counter 2x launch, Solar Beam, Acid Armor, Hurricane,
  Rest/Unbothered, Iron Defense, Psychic dome shatter — PLUS real Mega Evolution swaps for Mega
  finales!).

DIRECT = True (deterministic kinematic + VFX animation) for crisp, fast 16-runner CI rendering.
"""
from __future__ import annotations

import math
import random
from pathlib import Path

from simlab.three_d import poke_models

NAME = "pokemon_press"
DIRECT = True
FPS = 30
STAGE_FRAMES = 156  # 5.2 s per Pokémon (4 Pokémon = ~22 s tight high-retention Short!)

FONT_BLACK = Path(__file__).resolve().parents[3] / "assets" / "fonts" / "InterDisplay-Black.otf"
FONT_BOLD = Path(__file__).resolve().parents[3] / "assets" / "fonts" / "Inter-Bold.otf"

TYPE_COLORS = {
    "normal": "#9e9d74", "fire": "#ef7428", "water": "#3b92f6", "electric": "#f5c218",
    "grass": "#54ba38", "ice": "#52cde0", "fighting": "#c72d26", "poison": "#9e3ea1",
    "ground": "#d8aa4a", "flying": "#8478f5", "psychic": "#f54984", "bug": "#92b818",
    "rock": "#a89232", "ghost": "#7552a8", "dragon": "#6a32f5", "dark": "#56443a",
    "steel": "#8498b2", "fairy": "#e678b0",
}

# Iconic species-specific signature moves & comedic beats (Dex ID -> (move, behavior, verdict))
SPECIES_OVERRIDES = {
    # Burrow / dodge underground
    50: ("DIG!", "dig", "ESCAPED!"),
    51: ("DIG!", "dig", "ESCAPED!"),
    960: ("DIG!", "dig", "ESCAPED!"),
    # Ditto morphs into a purple counter-piston!
    132: ("TRANSFORM!", "transform_press", "OUTSMARTED!"),
    # Iconic self-destruct / explosion comedy
    74: ("SELF-DESTRUCT!", "explode", "BOOM!"),
    75: ("SELF-DESTRUCT!", "explode", "BOOM!"),
    76: ("ROCK BRACE!", "counter_launch", "LAUNCHED PRESS!"),
    100: ("SELF-DESTRUCT!", "explode", "EXPLODED!"),
    101: ("EXPLOSION!", "explode", "EXPLODED!"),
    204: ("EXPLOSION!", "explode", "BOOM!"),
    205: ("EXPLOSION!", "explode", "BOOM!"),
    # Teleport onto top rim of piston
    63: ("TELEPORT!", "teleport_top", "TELEPORTED!"),
    64: ("TELEPORT!", "teleport_top", "TELEPORTED!"),
    65: ("TELEPORT!", "teleport_top", "OUTSMARTED!"),
    280: ("TELEPORT!", "teleport_top", "TELEPORTED!"),
    281: ("TELEPORT!", "teleport_top", "TELEPORTED!"),
    # Counter 2x force launch
    202: ("COUNTER!", "counter_launch", "LAUNCHED 2X!"),
    360: ("COUNTER!", "counter_launch", "LAUNCHED 2X!"),
    # Sleep through it unfazed
    143: ("REST (UNFAZED)", "sleep_tank", "UNBOTHERED!"),
    289: ("SLACK OFF", "sleep_tank", "UNBOTHERED!"),
    446: ("REST (UNFAZED)", "sleep_tank", "UNBOTHERED!"),
    # Indestructible 230 DEF shell
    213: ("WITHDRAW!", "iron_shatter", "230 DEF WIN!"),
    # Inflate / bounce press sky-high
    39: ("INFLATE!", "inflate_bounce", "BOUNCED AWAY!"),
    40: ("INFLATE!", "inflate_bounce", "BOUNCED AWAY!"),
    174: ("BOUNCE!", "inflate_bounce", "BOUNCED AWAY!"),
    363: ("DEFENSE CURL!", "inflate_bounce", "BOUNCED AWAY!"),
    # Magnetic repulsion
    81: ("MAGNET RISE!", "magnet_repel", "REPELLED!"),
    82: ("MAGNET RISE!", "magnet_repel", "REPELLED!"),
    462: ("MAGNET RISE!", "magnet_repel", "REPELLED!"),
    299: ("MAGNET RISE!", "magnet_repel", "REPELLED!"),
    476: ("MAGNET RISE!", "magnet_repel", "REPELLED!"),
    # Iconic Ghost phase-through
    92: ("PHANTOM FORCE!", "phase_through", "PHASED THROUGH!"),
    93: ("PHANTOM FORCE!", "phase_through", "PHASED THROUGH!"),
    94: ("PHANTOM FORCE!", "phase_through", "PHASED THROUGH!"),
    778: ("DISGUISE!", "phase_through", "UNSCRATCHED!"),
    # Iconic Psychic & Steel shatters
    150: ("PSYCHIC!", "psychic_shatter", "PRESS SHATTERED!"),
    151: ("PSYCHIC!", "psychic_shatter", "PRESS SHATTERED!"),
    282: ("PSYCHIC!", "psychic_shatter", "BARRIER HELD!"),
    376: ("IRON DEFENSE!", "iron_shatter", "PRESS DESTROYED!"),
    208: ("IRON DEFENSE!", "iron_shatter", "PRESS DESTROYED!"),
    306: ("HEAVY SLAM!", "iron_shatter", "PRESS DESTROYED!"),
    379: ("IRON DEFENSE!", "iron_shatter", "PRESS DESTROYED!"),
    384: ("DRAGON ASCENT!", "hyper_shatter", "PRESS OBLITERATED!"),
    25: ("THUNDERBOLT!", "thunderbolt", "SHORT-CIRCUIT!"),
    6: ("FLAMETHROWER!", "melt_press", "MELTED PRESS!"),
}

# Popular fan-favorite hook Pokémon to occasionally pair with random Dex picks across all 1,025!
ICONIC_HOOKS = [
    1, 4, 6, 7, 9, 25, 39, 50, 54, 63, 65, 68, 76, 81, 94, 100, 129, 130, 131, 132, 133, 143, 149, 150, 151,
    197, 202, 208, 212, 213, 248, 249, 250, 257, 282, 306, 359, 362, 376, 382, 383, 384, 445, 448, 483, 484,
    487, 493, 609, 643, 644, 658, 700, 778, 800, 887, 937, 959, 1000, 1007, 1008,
]

STUDIOS = [
    {"bg": "#7b9eb0", "dark": False, "name": "kawaken_slate"},
    {"bg": "#8ea8b8", "dark": False, "name": "studio_sky"},
    {"bg": "#212633", "dark": True,  "name": "dark_lab"},
    {"bg": "#9ca3ad", "dark": False, "name": "steel_studio"},
]


def resolve_ability(pid: int, is_finale: bool = False):
    """Map ANY of the 1,025 Pokémon to a lore-accurate (move, behavior, verdict, use_mega)."""
    meta = poke_models.pokemon_meta(pid)
    use_mega = bool(is_finale and meta.get("mega"))
    if pid in SPECIES_OVERRIDES:
        move, beh, verd = SPECIES_OVERRIDES[pid]
        if use_mega:
            beh = "mega_shatter"
            verd = "MEGA DESTROYED!"
        return move, beh, verd, use_mega

    ptype = meta["t"][0]
    bst = meta.get("bst", 400)
    defense = meta.get("def", 70)
    wt = meta.get("wt", 200)

    if use_mega:
        return "MEGA EVOLUTION!", "mega_shatter", "MEGA DESTROYED!", True
    if ptype == "fire":
        return "FLAMETHROWER!", "melt_press", "MELTED PRESS!", False
    if ptype == "ice":
        return "ICE BEAM!", "freeze_press", "FROZEN SOLID!", False
    if ptype == "electric":
        return "THUNDERBOLT!", "thunderbolt", "SHORT-CIRCUIT!", False
    if ptype == "ghost":
        return "PHANTOM FORCE!", "phase_through", "PHASED THROUGH!", False
    if ptype == "psychic":
        return ("PSYCHIC!", "psychic_shatter", "PRESS SHATTERED!", False) if bst >= 470 else ("TELEPORT!", "teleport_top", "TELEPORTED!", False)
    if ptype == "water":
        return "HYDRO PUMP!", "water_blast", "BLASTED AWAY!", False
    if ptype == "steel":
        return "IRON DEFENSE!", "iron_shatter", "PRESS DESTROYED!", False
    if ptype == "rock":
        return ("IRON DEFENSE!", "iron_shatter", "PRESS SHATTERED!", False) if defense >= 95 else ("EXPLOSION!", "explode", "BOOM!", False)
    if ptype == "ground":
        return ("DIG!", "dig", "ESCAPED!", False) if wt < 700 else ("EARTHQUAKE!", "counter_launch", "LAUNCHED!", False)
    if ptype == "dragon":
        return "DRACO METEOR!", "hyper_shatter", "PRESS OBLITERATED!", False
    if ptype == "fighting":
        return "CLOSE COMBAT!", "counter_launch", "LAUNCHED PRESS!", False
    if ptype == "fairy":
        return "MOONBLAST!", "psychic_shatter", "BARRIER HELD!", False
    if ptype == "dark":
        return "DARK PULSE!", "teleport_top", "OUTSMARTED!", False
    if ptype == "grass":
        return "SOLAR BEAM!", "solar_blast", "BLASTED PRESS!", False
    if ptype == "poison":
        return "ACID ARMOR!", "melt_press", "CORRODED PRESS!", False
    if ptype == "flying":
        return "HURRICANE!", "counter_launch", "BLOWN AWAY!", False
    if ptype == "bug":
        return ("IRON DEFENSE!", "iron_shatter", "SHELL HELD!", False) if defense >= 95 else ("AGILITY!", "teleport_top", "DODGED!", False)
    # Normal type
    if bst >= 490:
        return "HYPER BEAM!", "hyper_shatter", "PRESS SHATTERED!", False
    return "BOUNCE!", "inflate_bounce", "BOUNCED AWAY!", False


def _used_pokemon_ids() -> set[int]:
    """Read previously posted/scheduled pokemon_press Dex IDs from state/3d.json so the bot
    cycles cleanly through ALL 1,025 Pokémon before repeating."""
    import json
    st_path = Path(__file__).resolve().parents[3] / "state" / "3d.json"
    used: set[int] = set()
    if not st_path.exists():
        return used
    try:
        posts = json.loads(st_path.read_text(encoding="utf-8")).get("posts", [])
        for p in posts:
            if p.get("template") != NAME:
                continue
            for pid in p.get("pokemon_ids") or []:
                try:
                    used.add(int(pid))
                except Exception:
                    pass
    except Exception:
        pass
    return used


def sample_params(rng):
    """Sample 4 distinct Pokémon covering ALL 1,025 National Dex Pokémon (#0001..#1025),
    prioritizing unseen Pokémon from `state/3d.json` so every single one of the 1,025 Pokémon
    gets featured before cycling again:
    - Round 1: Recognizable fan-favorite hook (prefers unseen hooks first for 1-second retention!)
    - Rounds 2 & 3: Fresh unseen picks across ALL 1,025 Pokémon (Gen 1–9) with varied ability behaviors
    - Round 4 (Finale): High-BST powerhouse (BST >= 520 or Mega Evolution capable!) for a huge climax
    """
    idx = poke_models.load_index()
    all_ids = [int(k) for k in sorted(idx.keys(), key=int)]   # ALL 1,025 Pokémon (1..1025)!
    used_ids = _used_pokemon_ids()
    unseen = [p for p in all_ids if p not in used_ids]
    if len(unseen) < 4:
        # Full 1,025 Pokédex cycle complete — reset pool cleanly!
        unseen = list(all_ids)
    unseen_set = set(unseen)

    hooks_unseen = [p for p in ICONIC_HOOKS if p in unseen_set]
    hooks_pool = hooks_unseen if hooks_unseen else unseen
    power_unseen = [p for p in unseen if idx[str(p)]["bst"] >= 520 or idx[str(p)].get("mega")]
    if power_unseen:
        power_pool = power_unseen
    else:
        # Once all 520+ BST powerhouses have been featured, pick from the strongest remaining unseen Pokémon!
        power_pool = sorted(unseen, key=lambda p: -idx[str(p)]["bst"])[:max(4, min(24, len(unseen)))]

    chosen = []
    used_behs = set()

    # Round 1: strong visual hook (unseen first)
    p1 = int(rng.choice(hooks_pool))
    chosen.append(p1)
    used_behs.add(resolve_ability(p1, False)[1])

    # Rounds 2 & 3: draw from ALL unseen 1..1025 Pokémon (preferring distinct ability animations!)
    for _ in range(2):
        picked = None
        pool = [p for p in unseen if p not in chosen] or [p for p in all_ids if p not in chosen]
        for _try in range(45):
            cand = int(rng.choice(pool))
            beh = resolve_ability(cand, False)[1]
            if beh not in used_behs:
                picked = cand
                used_behs.add(beh)
                break
        if picked is None:
            picked = int(rng.choice(pool))
        chosen.append(picked)

    # Round 4: Climactic powerhouse / Mega Evolution finale (unseen powerhouse first!)
    fin_cands = [p for p in power_pool if p not in chosen] or [p for p in unseen if p not in chosen] or [p for p in all_ids if p not in chosen]
    mega_cands = [p for p in fin_cands if idx[str(p)].get("mega")]
    if mega_cands and rng.random() < 0.55:
        p4 = int(rng.choice(mega_cands))
    else:
        p4 = int(rng.choice(fin_cands))
    chosen.append(p4)

    st_idx = int(rng.integers(len(STUDIOS)))
    return {
        "lineup": chosen,
        "studio": st_idx,
        "bg": STUDIOS[st_idx]["bg"],
        "seed": int(rng.integers(1 << 30)),
        "cam_side": float(rng.uniform(-0.14, 0.14)),
        "tonnage": int(rng.choice([100, 500, 1000])),
    }


def fingerprint(P):
    return {"lineup": P["lineup"]}


def plan(P):
    dark = STUDIOS[P.get("studio", 0) % len(STUDIOS)]["dark"]
    shots = []
    lineup = P["lineup"]
    for i, pid in enumerate(lineup):
        pid = int(pid)
        meta = poke_models.pokemon_meta(pid)
        is_fin = (i == len(lineup) - 1)
        move, beh, verdict, use_mega = resolve_ability(pid, is_finale=is_fin)
        shots.append({
            "frames": STAGE_FRAMES + (24 if is_fin else 0),
            "label": "",
            "sub": "",
            "stage": i,
            "total": len(lineup),
            "pid": pid,
            "name": meta["n"],
            "jp": meta.get("jp", ""),
            "ptype": meta["t"][0],
            "types": meta["t"],
            "move": move,
            "behavior": beh,
            "verdict": verdict,
            "use_mega": use_mega,
            "is_finale": is_fin,
            "dark": dark,
        })
    return shots


def facts(P):
    names = [poke_models.pokemon_meta(int(p))["n"] for p in P["lineup"]]
    return {
        "pokemon": names,
        "stages": names,
        "finale": names[-1],
        "tonnage": P.get("tonnage", 500),
        "topic": "Pokemon vs Hydraulic Press",
    }


def hud(P, shot, t):
    return []


def _hex2rgba(hx, a=255):
    h = hx.lstrip("#")
    return (int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16), a)


def overlay(img, P, shot, t):
    """Minimalist studio-grade Shorts HUD (Blendy Craft / Kawaken editorial aesthetic)."""
    from simlab.three_d import hud_ui

    tons = P.get("tonnage", 500)
    name = shot["name"]
    if shot.get("use_mega") and t >= 2.15:
        name = f"Mega {name}"
    type_rgb = hud_ui.hex_rgb(TYPE_COLORS.get(shot["ptype"], "#5588dd"))
    types_str = " / ".join(x.upper() for x in shot.get("types", [shot["ptype"]]))

    hud_ui.draw_studio_header(
        img,
        eyebrow=f"POKÉMON VS {tons}-TON PRESS",
        title=name,
        meta_text=f"#{shot['pid']:04d}  ·  {types_str}",
        accent=type_rgb,
        light_text=True,
        step=shot["stage"],
        total=shot["total"],
        y_top=158,
        title_size=84,
    )

    # Clean single-slot frosted toast (move callout -> hands off cleanly to verdict, zero overlap!)
    t_move_in, t_move_out = 1.62, 3.18
    t_verd_in = 3.26
    if t_move_in <= t < t_move_out:
        pop = min(1.0, (t - t_move_in) / 0.16) * min(1.0, (t_move_out - t) / 0.18)
        hud_ui.draw_verdict_toast(img, shot["move"].rstrip("!"), accent=type_rgb, pop=pop, dark_bg=True, y=1588)
    elif t >= t_verd_in:
        pop = min(1.0, (t - t_verd_in) / 0.18)
        if shot.get("is_finale"):
            v_accent = (245, 190, 48)
        elif shot["behavior"] == "explode":
            v_accent = (242, 82, 54)
        else:
            v_accent = (52, 211, 134)
        hud_ui.draw_verdict_toast(img, shot["verdict"].rstrip("!"), accent=v_accent, pop=pop, dark_bg=True, y=1588)

    hud_ui.draw_watermark(img, "@Sim-labz", light_text=True, y=1726)
    return img


def _make_emissive(name, col, strength, bl):
    m = bl.material(name, col, "emission", vivid=False)
    bl._inp(m.node_tree.nodes.get("Principled BSDF"), "Emission Strength", strength)
    return m


def _make_translucent_glow(name, col, strength, alpha, bl):
    import bpy
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    em = nt.nodes.new("ShaderNodeEmission")
    em.inputs["Color"].default_value = bl.hex_rgba(col)
    em.inputs["Strength"].default_value = strength
    tr = nt.nodes.new("ShaderNodeBsdfTransparent")
    tr.inputs["Color"].default_value = (1, 1, 1, 1)
    mix = nt.nodes.new("ShaderNodeMixShader")
    mix.inputs[0].default_value = alpha
    nt.links.new(tr.outputs[0], mix.inputs[1])
    nt.links.new(em.outputs[0], mix.inputs[2])
    nt.links.new(mix.outputs[0], out.inputs["Surface"])
    return m


def build(P, shot, quality):
    import bpy
    from simlab.three_d import bl

    F = shot["frames"]
    pid = int(shot["pid"])
    beh = shot["behavior"]
    use_mega = bool(shot.get("use_mega"))
    rng = random.Random(P["seed"] + shot["stage"] * 2027)
    st = STUDIOS[P.get("studio", 0) % len(STUDIOS)]

    bl.reset(frames=F, samples=16, quality=quality)
    bl.studio(st["bg"], light="dramatic" if st["dark"] else "soft", world_strength=0.6)

    # Kawaken-style circular machined brushed-steel pedestal/anvil
    ped_top = 0.62
    steel_ped = bl.textured("ped_steel", "brushed", color="#b8bec8")
    steel_rim = bl.textured("ped_rim", "chrome")
    bpy.ops.mesh.primitive_cylinder_add(radius=0.72, depth=ped_top, vertices=72, location=(0, 0, ped_top / 2))
    anvil = bpy.context.active_object
    anvil.name = "anvil"
    bv = anvil.modifiers.new("bev", "BEVEL"); bv.width = 0.018; bv.segments = 3; bv.limit_method = "ANGLE"
    wn = anvil.modifiers.new("wn", "WEIGHTED_NORMAL"); wn.keep_sharp = True
    bl.smooth(anvil)
    bl.assign(anvil, steel_ped)

    bpy.ops.mesh.primitive_torus_add(major_radius=0.72, minor_radius=0.016, major_segments=64, minor_segments=16,
                                     location=(0, 0, ped_top - 0.02))
    collar = bpy.context.active_object
    bl.smooth(collar)
    bl.assign(collar, steel_rim)

    # Heavy brushed-steel cylindrical hydraulic press piston
    plate_h = 0.34
    plate_r = 0.56
    piston_root = bpy.data.objects.new("piston_root", None)
    piston_root.location = (0, 0, 2.45)
    bpy.context.scene.collection.objects.link(piston_root)

    piston_mat = bl.textured("piston_steel", "brushed", color="#ced4de")
    bpy.ops.mesh.primitive_cylinder_add(radius=plate_r, depth=plate_h, vertices=72, location=(0, 0, 0))
    plate = bpy.context.active_object
    plate.name = "press_plate"
    bv2 = plate.modifiers.new("bev", "BEVEL"); bv2.width = 0.018; bv2.segments = 3; bv2.limit_method = "ANGLE"
    wn2 = plate.modifiers.new("wn", "WEIGHTED_NORMAL"); wn2.keep_sharp = True
    bl.smooth(plate)
    bl.assign(plate, piston_mat)
    plate.parent = piston_root

    bpy.ops.mesh.primitive_cylinder_add(radius=0.22, depth=2.8, vertices=48, location=(0, 0, plate_h / 2 + 1.4))
    rod = bpy.context.active_object
    rod.name = "press_rod"
    bl.smooth(rod)
    bl.assign(rod, steel_rim)
    rod.parent = piston_root

    # IMPORT REAL 3D POKÉMON MODEL (.glb) normalized cleanly to sit on z = ped_top!
    poke, pinfo = poke_models.import_pokemon(pid, loc=(0, 0, ped_top), target_h=0.66, max_w=0.86, mega=False)
    ph = max(0.32, min(0.75, pinfo["height"]))
    prig = pinfo.get("rig")

    # Optional real Mega Evolution `.glb` model for Mega Finale swaps!
    mega_poke = None
    mrig = None
    if use_mega:
        mega_poke, minfo = poke_models.import_pokemon(pid, loc=(0, 0, -20.0), target_h=0.76, max_w=0.96, mega=True, name_prefix="mega")
        mrig = minfo.get("rig")

    # Ability-specific 3D VFX objects
    vfx_objs = []
    piston_shards = []
    shield_obj = None

    if beh in ("psychic_shatter", "iron_shatter", "hyper_shatter", "mega_shatter"):
        for k in range(28):
            a = rng.uniform(0, 2 * math.pi)
            rad = rng.uniform(0.05, 0.46)
            sz = rng.uniform(0.09, 0.22)
            sh = bl.box(f"psh_{k}", (sz, sz * rng.uniform(0.6, 1.3), sz * rng.uniform(0.5, 1.1)),
                        (0, 0, -20), bevel=0.008)
            bl.assign(sh, steel_rim if k % 3 == 0 else piston_mat)
            vx = math.cos(a) * rng.uniform(1.6, 4.5)
            vy = math.sin(a) * rng.uniform(1.6, 4.5)
            vz = rng.uniform(1.2, 4.6)
            av = (rng.uniform(-12, 12), rng.uniform(-12, 12), rng.uniform(-12, 12))
            piston_shards.append((sh, (math.cos(a) * rad, math.sin(a) * rad), (vx, vy, vz), av))

    if beh in ("psychic_shatter", "hyper_shatter", "mega_shatter"):
        col_dome = {"psychic_shatter": "#d054ff", "hyper_shatter": "#ff9e22", "mega_shatter": "#ff4de0"}[beh]
        col_ring = {"psychic_shatter": "#e070ff", "hyper_shatter": "#ffd84a", "mega_shatter": "#4ce8ff"}[beh]
        bpy.ops.mesh.primitive_uv_sphere_add(radius=0.46, segments=36, ring_count=20, location=(0, 0, -20))
        shield_obj = bpy.context.active_object
        bl.smooth(shield_obj)
        bl.assign(shield_obj, _make_translucent_glow("aura_dome", col_dome, 6.0, 0.42, bl))
        ring_m = _make_emissive("aura_ring", col_ring, 10.0, bl)
        for k in range(3):
            bpy.ops.mesh.primitive_torus_add(major_radius=0.44 + k * 0.09, minor_radius=0.015,
                                             major_segments=48, minor_segments=12, location=(0, 0, -20))
            rg = bpy.context.active_object
            bl.smooth(rg); bl.assign(rg, ring_m)
            vfx_objs.append(rg)

    elif beh == "iron_shatter":
        ring_m = _make_emissive("iron_ring", "#66d4ff", 10.0, bl)
        for k in range(3):
            bpy.ops.mesh.primitive_torus_add(major_radius=0.42 + k * 0.09, minor_radius=0.016,
                                             major_segments=48, minor_segments=12, location=(0, 0, -20))
            rg = bpy.context.active_object
            bl.smooth(rg); bl.assign(rg, ring_m)
            vfx_objs.append(rg)

    elif beh == "thunderbolt":
        bolt_m = _make_emissive("zap_bolt", "#ffea3a", 18.0, bl)
        bolt_c = _make_emissive("zap_cyan", "#66e8ff", 16.0, bl)
        for k in range(10):
            a = 2 * math.pi * k / 10
            b = bl.box(f"bolt_{k}", (0.018, 0.018, 0.40), (0, 0, -20), bevel=0.002)
            bl.assign(b, bolt_m if k % 3 else bolt_c)
            vfx_objs.append((b, a))

    elif beh == "explode":
        bpy.ops.mesh.primitive_uv_sphere_add(radius=0.38, segments=32, ring_count=18, location=(0, 0, -20))
        shield_obj = bpy.context.active_object
        bl.smooth(shield_obj)
        bl.assign(shield_obj, _make_translucent_glow("exp_dome", "#ff6a14", 12.0, 0.72, bl))
        emb_m = _make_emissive("exp_emb", "#ffaa22", 14.0, bl)
        for k in range(24):
            bpy.ops.mesh.primitive_ico_sphere_add(radius=rng.uniform(0.03, 0.075), subdivisions=1, location=(0, 0, -20))
            sp = bpy.context.active_object
            bl.assign(sp, emb_m)
            a = rng.uniform(0, 2 * math.pi)
            vfx_objs.append((sp, math.cos(a) * rng.uniform(1.5, 4.8), math.sin(a) * rng.uniform(1.5, 4.8), rng.uniform(1.5, 5.2)))

    elif beh in ("melt_press", "water_blast", "solar_blast"):
        jet_col = {"melt_press": "#ff5e12", "water_blast": "#28b8ff", "solar_blast": "#4eff66"}[beh]
        flm_m = _make_translucent_glow("beam_jet", jet_col, 12.0, 0.58, bl)
        for k in range(6):
            bpy.ops.mesh.primitive_uv_sphere_add(radius=0.055 + 0.024 * k, segments=20, ring_count=12, location=(0, 0, -20))
            fb = bpy.context.active_object
            bl.smooth(fb); bl.assign(fb, flm_m)
            vfx_objs.append(fb)
        if beh == "melt_press":
            hot_m = bl.lava_material("molten_piston")
            bpy.ops.mesh.primitive_cylinder_add(radius=plate_r + 0.012, depth=plate_h * 0.92, vertices=48, location=(0, 0, -20))
            shield_obj = bpy.context.active_object
            bl.smooth(shield_obj); bl.assign(shield_obj, hot_m)

    elif beh == "freeze_press":
        ice_m = bl.glass_material("ice_block", tint="#d8f6ff", edge="#44c8ff", density=5.0, rough=0.05, ior=1.31)
        for k in range(10):
            a = 2 * math.pi * k / 10
            bpy.ops.mesh.primitive_cone_add(radius1=0.17, radius2=0.02, depth=0.68, vertices=6, location=(0, 0, -20))
            sp = bpy.context.active_object
            bl.assign(sp, ice_m)
            vfx_objs.append((sp, a))
        bpy.ops.mesh.primitive_ico_sphere_add(radius=0.66, subdivisions=1, location=(0, 0, -20))
        shield_obj = bpy.context.active_object
        bl.assign(shield_obj, ice_m)

    elif beh == "magnet_repel":
        ring_r = _make_emissive("mag_r", "#ff3b5c", 10.0, bl)
        ring_b = _make_emissive("mag_b", "#38a8ff", 10.0, bl)
        for k in range(5):
            bpy.ops.mesh.primitive_torus_add(major_radius=0.38 + k * 0.06, minor_radius=0.016,
                                             major_segments=48, minor_segments=12, location=(0, 0, -20))
            rg = bpy.context.active_object
            bl.smooth(rg); bl.assign(rg, ring_r if k % 2 == 0 else ring_b)
            vfx_objs.append(rg)

    elif beh == "counter_launch":
        bpy.ops.mesh.primitive_uv_sphere_add(radius=0.38, segments=32, ring_count=18, location=(0, 0, -20))
        shield_obj = bpy.context.active_object
        bl.smooth(shield_obj)
        bl.assign(shield_obj, _make_translucent_glow("cnt_wave", "#38f2ff", 11.0, 0.56, bl))

    elif beh in ("teleport_top", "phase_through"):
        ring_m = _make_emissive("warp_ring", "#b65aff", 12.0, bl)
        for k in range(3):
            bpy.ops.mesh.primitive_torus_add(major_radius=0.34 + k * 0.08, minor_radius=0.016,
                                             major_segments=48, minor_segments=12, location=(0, 0, -20))
            rg = bpy.context.active_object
            bl.smooth(rg); bl.assign(rg, ring_m)
            vfx_objs.append(rg)

    elif beh == "transform_press":
        ditto_p_mat = bl.material("ditto_press_m", "#c98be8", "glossy", rough=0.18)
        bpy.ops.mesh.primitive_cylinder_add(radius=plate_r * 0.88, depth=plate_h * 0.9, vertices=48, location=(0, 0, -20))
        shield_obj = bpy.context.active_object
        bl.smooth(shield_obj); bl.assign(shield_obj, ditto_p_mat)

    elif beh == "dig":
        # Subtle dust/dirt ring around the burrow point on the anvil!
        dirt_m = bl.material("dig_dirt", "#6a4c36", "stone", rough=0.88, vivid=False)
        for k in range(10):
            a = 2 * math.pi * k / 10
            bpy.ops.mesh.primitive_ico_sphere_add(radius=0.055 + 0.02 * (k % 3), subdivisions=1,
                                                  location=(0.24 * math.cos(a), 0.24 * math.sin(a), -20))
            rk = bpy.context.active_object
            bl.assign(rk, dirt_m)
            vfx_objs.append((rk, 0.24 * math.cos(a), 0.24 * math.sin(a)))

    # Camera framed cleanly like Kawaken 3DCG
    cam_base = (P["cam_side"] * 2.2, -3.65, ped_top + 0.65)
    cam = bl.camera(cam_base, (0, 0, ped_top + 0.50), lens=46)
    g = 9.81

    z_top = 2.55
    z_close = ped_top + ph + plate_h / 2 + 0.04
    z_slam = ped_top + plate_h / 2 + 0.005

    def apply(scene, *a):
        f = scene.frame_current + scene.frame_subframe - 1
        t = f / FPS
        shake = 0.0

        poke.location = (0.0, 0.0, ped_top)
        poke.scale = (1.0, 1.0, 1.0)
        poke.rotation_euler = (0.0, 0.0, 0.0)
        if mega_poke is not None:
            mega_poke.location = (0.0, 0.0, -20.0)
            mega_poke.scale = (1.0, 1.0, 1.0)
        plate.hide_render = False
        rod.hide_render = False
        piston_root.rotation_euler = (0.0, 0.0, 0.0)
        piston_root.scale = (1.0, 1.0, 1.0)
        for (sh, _, _, _) in piston_shards:
            sh.location = (0, 0, -20)

        if beh == "dig":
            if t < 1.50:
                u = t / 1.50
                pz = z_top + (z_close + 0.08 - z_top) * u
                for (rk, rx, ry) in vfx_objs:
                    rk.location = (rx, ry, -20)
            elif t < 1.95:
                u = (t - 1.50) / 0.45
                pz = z_close + 0.08 + (z_slam - (z_close + 0.08)) * (u * u)
                du = min(1.0, (t - 1.50) / 0.24)
                poke.location = (0, 0, ped_top - du * (ph + 0.25))
                for (rk, rx, ry) in vfx_objs:
                    rk.location = (rx, ry, ped_top + 0.03)
                if t > 1.88:
                    shake = 0.06
            elif t < 2.95:
                pz = z_slam
                poke.location = (0, 0, ped_top - (ph + 0.25))
            else:
                u = min(1.0, (t - 2.95) / 0.9)
                pz = z_slam + (z_top - z_slam) * (1 - (1 - u) ** 2)
                pu = min(1.0, max(0.0, (t - 3.35) / 0.35))
                poke.location = (0, 0, ped_top - (1 - pu) * (ph + 0.25) + 0.04 * math.sin(pu * math.pi))
            piston_root.location = (0, 0, pz)

        elif beh == "transform_press":
            if t < 1.55:
                u = t / 1.55
                pz = z_top + (z_close - 0.06 - z_top) * u
                shield_obj.location = (0, 0, -20)
            elif t < 2.35:
                u = (t - 1.55) / 0.80
                pz = (z_close - 0.06) + (ped_top + 0.08 + plate_h / 2 - (z_close - 0.06)) * u
                poke.scale = (1.0 + 0.72 * u, 1.0 + 0.72 * u, max(0.18, 1.0 - 0.82 * u))
                shield_obj.location = (0, 0, -20)
            elif t < 2.85:
                u = (t - 2.35) / 0.50
                poke.location = (0, 0, -20)
                cur_h = 0.08 + u * 0.78
                shield_obj.location = (0, 0, ped_top + cur_h / 2)
                shield_obj.scale = (1.0, 1.0, cur_h / (plate_h * 0.9))
                pz = ped_top + cur_h + plate_h / 2
                shake = 0.04
            else:
                u = min(1.0, (t - 2.85) / 0.75)
                poke.location = (0, 0, -20)
                cur_h = 0.86 + u * 0.52
                shield_obj.location = (0, 0, ped_top + cur_h / 2)
                shield_obj.scale = (1.0, 1.0, cur_h / (plate_h * 0.9))
                pz = ped_top + cur_h + plate_h / 2 + u * 0.45
            piston_root.location = (0, 0, pz)

        elif beh == "explode":
            if t < 1.55:
                u = t / 1.55
                pz = z_top + (z_close - 0.05 - z_top) * u
                shield_obj.location = (0, 0, -20)
                for (sp, _, _, _) in vfx_objs:
                    sp.location = (0, 0, -20)
            elif t < 2.15:
                tc = t - 1.55
                pz = z_close - 0.05 - 0.05 * (tc / 0.6)
                sw = 1.0 + 0.35 * (tc / 0.6) + 0.05 * math.sin(tc * 55)
                poke.scale = (sw, sw, sw)
                poke.location = (0.025 * math.sin(tc * 60), 0, ped_top)
                shield_obj.location = (0, 0, -20)
                for (sp, _, _, _) in vfx_objs:
                    sp.location = (0, 0, -20)
                shake = 0.03
            else:
                dt = t - 2.15
                poke.location = (0, 0, -20)
                pz = z_close - 0.1 + dt * 5.2
                piston_root.rotation_euler = (dt * 0.4, dt * 0.7, 0)
                if dt < 1.0:
                    s = 0.6 + dt * 4.2
                    shield_obj.location = (0, 0, ped_top + 0.35)
                    shield_obj.scale = (s, s, s)
                else:
                    shield_obj.location = (0, 0, -20)
                for (sp, vx, vy, vz) in vfx_objs:
                    z_p = max(0.04, ped_top + 0.25 + vz * dt - 0.5 * g * dt * dt)
                    sp.location = (vx * dt, vy * dt, z_p)
                shake = 0.12 * math.exp(-dt * 4.5)
            piston_root.location = (0, 0, pz)

        elif beh == "phase_through":
            if t < 1.65:
                u = t / 1.65
                pz = z_top + (z_close + 0.06 - z_top) * u
                poke.location = (0, 0, ped_top + 0.02 * math.sin(t * 5))
                for rg in vfx_objs:
                    rg.location = (0, 0, -20)
            elif t < 2.55:
                u = (t - 1.65) / 0.90
                pz = z_close + 0.06 + (z_slam - (z_close + 0.06)) * min(1.0, u * 1.4)
                gu = max(0.0, (u - 0.25) / 0.75)
                poke.location = (0.35 * gu, -0.26 * gu, ped_top + gu * (plate_h + 0.04))
                for k, rg in enumerate(vfx_objs):
                    s = 0.5 + u * (1.2 + k * 0.25)
                    rg.location = (0, 0, ped_top + 0.18 + k * 0.14)
                    rg.scale = (s, s, 1.0)
                if 0.6 < u < 0.8:
                    shake = 0.05
            else:
                dt = t - 2.55
                pz = z_slam
                poke.location = (0.35, -0.26, z_slam + plate_h / 2 + 0.02 + 0.03 * math.sin(dt * 6))
                poke.rotation_euler = (0.0, 0.0, 0.16 * math.sin(dt * 4))
                for rg in vfx_objs:
                    rg.location = (0, 0, -20)
            piston_root.location = (0, 0, pz)

        elif beh == "thunderbolt":
            if t < 1.55:
                u = t / 1.55
                pz = z_top + (z_close + 0.05 - z_top) * u
                for (b, _) in vfx_objs:
                    b.location = (0, 0, -20)
            elif t < 3.05:
                tc = t - 1.55
                pz = z_close + 0.05 + 0.04 * math.sin(tc * 55) + 0.18 * (tc / 1.5)
                poke.scale = (1.0 + 0.05 * math.sin(tc * 40), 1.0, 1.0 + 0.06 * math.sin(tc * 40))
                for idx, (b, a) in enumerate(vfx_objs):
                    jit = 0.12 * math.sin(tc * 65 + idx * 1.9)
                    rad = 0.14 + 0.22 * (idx % 3) * 0.5
                    b.location = (math.cos(a + tc * 4) * rad, math.sin(a + tc * 4) * rad,
                                  ped_top + ph * 0.72 + 0.22 * (idx % 2))
                    b.rotation_euler = (jit * 3.5, jit * 2.8, a + tc * 6)
                shake = 0.055
            else:
                dt = t - 3.05
                pz = z_close + 0.23 + min(1.3, dt * 1.8)
                piston_root.rotation_euler = (0.08 * math.sin(dt * 30) * math.exp(-dt * 2), 0.12, 0)
                for (b, _) in vfx_objs:
                    b.location = (0, 0, -20)
                poke.location = (0, 0, ped_top + abs(math.sin(dt * 7)) * 0.10 * math.exp(-dt))
            piston_root.location = (0, 0, pz)

        elif beh == "inflate_bounce":
            if t < 1.50:
                u = t / 1.50
                pz = z_top + (z_close - z_top) * u
            elif t < 2.25:
                u = (t - 1.50) / 0.75
                sc = 1.0 + 0.95 * (u * u * (3 - 2 * u))
                poke.scale = (sc, sc, sc)
                pz = max(z_close, ped_top + ph * sc + plate_h / 2)
                shake = 0.03
            else:
                dt = t - 2.25
                sc = 1.95 - 0.15 * math.exp(-dt * 4) * math.cos(dt * 18)
                poke.scale = (sc, sc, sc)
                pz = ped_top + ph * 1.95 + plate_h / 2 + dt * 3.8
                shake = 0.05 * math.exp(-dt * 5)
            piston_root.location = (0, 0, pz)

        elif beh == "magnet_repel":
            if t < 1.50:
                u = t / 1.50
                pz = z_top + (z_close + 0.16 - z_top) * u
                poke.location = (0, 0, ped_top + 0.05 + 0.03 * math.sin(t * 5))
                for rg in vfx_objs:
                    rg.location = (0, 0, -20)
            elif t < 3.00:
                tc = t - 1.50
                pz = z_close + 0.16 + 0.28 * (tc / 1.5) + 0.06 * math.sin(tc * 22)
                poke.location = (0, 0, ped_top + 0.05 + 0.03 * math.sin(tc * 22))
                for k, rg in enumerate(vfx_objs):
                    ph_k = (tc * 2.2 + k / len(vfx_objs)) % 1.0
                    rg.location = (0, 0, ped_top + ph * 0.65 + ph_k * max(0.15, pz - plate_h / 2 - (ped_top + ph * 0.65)))
                    s = 0.7 + 0.55 * ph_k
                    rg.scale = (s, s, 1.0)
                shake = 0.025
            else:
                dt = t - 3.00
                pz = z_close + 0.44 + dt * 2.8
                poke.location = (0, 0, ped_top + 0.08 + 0.04 * math.sin(dt * 6))
                for rg in vfx_objs:
                    rg.location = (0, 0, -20)
            piston_root.location = (0, 0, pz)

        elif beh in ("melt_press", "water_blast", "solar_blast"):
            if t < 1.55:
                u = t / 1.55
                pz = z_top + (z_close + 0.18 - z_top) * u
                if shield_obj:
                    shield_obj.location = (0, 0, -20)
                for fb in vfx_objs:
                    fb.location = (0, 0, -20)
            elif t < 3.25:
                tc = t - 1.55
                u = tc / 1.70
                if beh == "melt_press":
                    pz = z_close + 0.18 - 0.05 * math.sin(u * math.pi)
                else:
                    pz = z_close + 0.18 + 1.15 * (u ** 1.4)
                poke.rotation_euler = (-0.22, 0, 0)
                for k, fb in enumerate(vfx_objs):
                    ph_k = (tc * 3.0 + k / len(vfx_objs)) % 1.0
                    fb.location = (0.04 * math.sin(tc * 25 + k), -0.04 * (1 - ph_k),
                                   ped_top + ph * 0.75 + ph_k * max(0.2, pz - plate_h / 2 - (ped_top + ph * 0.75)))
                    s = 0.55 + 0.9 * ph_k
                    fb.scale = (s, s, s)
                if shield_obj:
                    shield_obj.location = (0, 0, pz)
                    melt_sc = max(0.25, 1.0 - max(0.0, u - 0.35) * 1.1)
                    piston_root.scale = (1.0 + 0.24 * u, 1.0 + 0.24 * u, melt_sc)
                    shield_obj.scale = (1.02 + 0.25 * u, 1.02 + 0.25 * u, melt_sc)
                shake = 0.03
            else:
                dt = t - 3.25
                pz = (z_close + 0.18 + dt * 1.4) if beh == "melt_press" else (z_close + 1.33 + dt * 2.2)
                if shield_obj:
                    piston_root.scale = (1.1, 1.1, 0.25)
                    shield_obj.location = (0, 0, pz)
                    shield_obj.scale = (1.12, 1.12, 0.26)
                for fb in vfx_objs:
                    fb.location = (0, 0, -20)
            piston_root.location = (0, 0, pz)

        elif beh == "freeze_press":
            if t < 1.55:
                u = t / 1.55
                pz = z_top + (z_close + 0.16 - z_top) * u
                shield_obj.location = (0, 0, -20)
                for (sp, _) in vfx_objs:
                    sp.location = (0, 0, -20)
                piston_root.location = (0, 0, pz)
            else:
                tc = t - 1.55
                u = min(1.0, tc / 0.85)
                pz = z_close + 0.16 - 0.04 * (1 - u)
                shield_obj.location = (0, 0, pz)
                s = 0.05 + 1.02 * u
                shield_obj.scale = (s, s, s * 0.72)
                for idx, (sp, a) in enumerate(vfx_objs):
                    su = min(1.0, max(0.0, (tc - idx * 0.05) / 0.35))
                    if su > 0:
                        sp.location = (math.cos(a) * 0.45 * su, math.sin(a) * 0.45 * su, pz - 0.05)
                        sp.rotation_euler = (math.sin(a) * 0.9, -math.cos(a) * 0.9, a)
                        sp.scale = (su, su, su)
                    else:
                        sp.location = (0, 0, -20)
                if tc > 1.2:
                    piston_root.location = (0.015 * math.sin(tc * 50) * math.exp(-(tc - 1.2)), 0, pz)
                else:
                    shake = 0.03 * (1 - u)
                    piston_root.location = (0, 0, pz)

        elif beh == "teleport_top":
            if t < 1.55:
                u = t / 1.55
                pz = z_top + (z_close + 0.06 - z_top) * u
                for rg in vfx_objs:
                    rg.location = (0, 0, -20)
            elif t < 1.85:
                u = (t - 1.55) / 0.30
                pz = z_close + 0.06 + (z_slam - (z_close + 0.06)) * (u * u)
                poke.scale = (max(0.01, 1 - u * 1.4), max(0.01, 1 - u * 1.4), 1 + u * 1.5)
                if u > 0.65:
                    poke.location = (0, 0, -20)
                for k, rg in enumerate(vfx_objs):
                    s = 0.3 + u * (1.5 + k * 0.3)
                    rg.location = (0, 0, ped_top + 0.24 + k * 0.1)
                    rg.scale = (s, s, 1.0)
            else:
                dt = t - 1.85
                pz = z_slam
                if dt < 0.18:
                    shake = 0.08 * (1 - dt / 0.18)
                if dt > 0.55:
                    ru = min(1.0, (dt - 0.55) / 0.25)
                    poke.location = (0.35, -0.26, z_slam + plate_h / 2 + 0.02)
                    poke.scale = (ru, ru, ru)
                    for k, rg in enumerate(vfx_objs):
                        if dt < 1.05:
                            s = 0.4 + (dt - 0.55) * 2.2
                            rg.location = (0.35, -0.26, z_slam + plate_h / 2 + 0.16 + k * 0.08)
                            rg.scale = (s, s, 1.0)
                        else:
                            rg.location = (0, 0, -20)
                else:
                    poke.location = (0, 0, -20)
                    for rg in vfx_objs:
                        rg.location = (0, 0, -20)
            piston_root.location = (0, 0, pz)

        elif beh == "counter_launch":
            if t < 1.50:
                u = t / 1.50
                pz = z_top + (z_close - z_top) * u
                shield_obj.location = (0, 0, -20)
            elif t < 2.45:
                u = (t - 1.50) / 0.95
                pz = z_close - 0.18 * u
                poke.scale = (1.0 + 0.38 * u, 1.0 + 0.38 * u, max(0.58, 1.0 - 0.42 * u))
                shield_obj.location = (0, 0, ped_top + ph * 0.5)
                s = 0.45 + 0.85 * u
                shield_obj.scale = (s, s, s)
                shake = 0.035
            else:
                dt = t - 2.45
                wb = 1.0 + 0.20 * math.exp(-dt * 5) * math.cos(dt * 24)
                poke.scale = (1 / math.sqrt(wb), 1 / math.sqrt(wb), wb)
                pz = z_close - 0.18 + dt * 6.8
                if dt < 0.7:
                    shield_obj.location = (0, 0, ped_top + ph * 0.55)
                    s = 1.3 + dt * 3.8
                    shield_obj.scale = (s, s, s)
                else:
                    shield_obj.location = (0, 0, -20)
                shake = 0.11 * math.exp(-dt * 4.5)
            piston_root.location = (0, 0, pz)

        elif beh == "sleep_tank":
            z_belly = ped_top + ph + plate_h / 2
            if t < 1.55:
                u = t / 1.55
                pz = z_top + (z_belly - z_top) * u
                poke.scale = (1.0 + 0.025 * math.sin(t * 2.5), 1.0, 1.0 + 0.025 * math.cos(t * 2.5))
                piston_root.location = (0, 0, pz)
            elif t < 3.05:
                tc = t - 1.55
                pz = z_belly - 0.06 * (tc / 1.5) + 0.015 * math.sin(tc * 55)
                poke.scale = (1.0 + 0.07 * (tc / 1.5), 1.0 + 0.07 * (tc / 1.5), 1.0 - 0.06 * (tc / 1.5))
                piston_root.rotation_euler = (0.0, 0.14 * (tc / 1.5) + 0.02 * math.sin(tc * 50), 0.0)
                piston_root.location = (0, 0, pz)
                shake = 0.045
            else:
                dt = t - 3.05
                pz = max(0.25, z_belly - 0.06 - 0.5 * g * dt * dt * 0.4)
                piston_root.location = (dt * 1.85, 0.0, pz)
                piston_root.rotation_euler = (0.0, 0.14 + dt * 2.2, 0.0)
                poke.scale = (1.0 + 0.04 * math.exp(-dt * 4) * math.cos(dt * 16), 1.0, 1.0)
                shake = 0.07 * math.exp(-dt * 5)

        else:
            # Climactic SHATTER finales: psychic_shatter, iron_shatter, hyper_shatter, mega_shatter!
            z_stop = ped_top + ph + plate_h / 2 + 0.10
            if beh == "mega_shatter" and mega_poke is not None and t >= 2.15:
                # SWAP TO REAL IMPORTED MEGA EVOLUTION 3D GLB MODEL IN A PRISMATIC FLASH!
                poke.location = (0.0, 0.0, -20.0)
                mega_poke.location = (0.0, 0.0, ped_top)
                pop = min(1.0, (t - 2.15) / 0.22)
                s_m = 0.65 + 0.35 * pop + 0.06 * math.sin(pop * math.pi)
                mega_poke.scale = (s_m, s_m, s_m)

            if t < 1.55:
                u = t / 1.55
                pz = z_top + (z_stop - z_top) * u
                if shield_obj:
                    shield_obj.location = (0, 0, -20)
                for rg in vfx_objs:
                    rg.location = (0, 0, -20)
            elif t < 3.00:
                tc = t - 1.55
                pz = z_stop + 0.015 * math.sin(tc * 60)
                if shield_obj:
                    shield_obj.location = (0, 0, ped_top + ph * 0.55)
                    # Big blinding flash right at Mega Evolution swap (t ~ 2.15)
                    burst = 0.55 * math.exp(-((t - 2.15) / 0.16) ** 2) if beh == "mega_shatter" else 0.0
                    s = 0.95 + 0.12 * math.sin(tc * 16) + burst
                    shield_obj.scale = (s, s, s)
                for k, rg in enumerate(vfx_objs):
                    rg.location = (0, 0, ped_top + 0.22 + k * 0.22)
                    s = 0.88 + 0.28 * math.sin(tc * 12 + k)
                    rg.scale = (s, s, 1.0)
                shake = 0.055
            else:
                dt = t - 3.00
                pz = z_stop + 0.8
                plate.hide_render = True
                rod.hide_render = True
                if shield_obj:
                    shield_obj.location = (0, 0, -20)
                for rg in vfx_objs:
                    rg.location = (0, 0, -20)
                for (sh, (ox, oy), (vx, vy, vz), av) in piston_shards:
                    z_s = z_stop + vz * dt - 0.5 * g * dt * dt
                    if z_s < 0.06:
                        z_s = 0.06 + abs(z_s - 0.06) * 0.22 * math.exp(-dt * 2.5)
                        sh.location = (ox + vx * dt * 0.65, oy + vy * dt * 0.65, z_s)
                    else:
                        sh.location = (ox + vx * dt, oy + vy * dt, z_s)
                    sh.rotation_euler = (av[0] * dt, av[1] * dt, av[2] * dt)
                shake = 0.11 * math.exp(-dt * 4.5)
            piston_root.location = (0, 0, pz)

        # Real skeletal bone rigging animation (look up at press, raise arms/brace, roar/attack, celebrate!)
        poke_models.pose_pokemon_rig(
            prig, t, beh,
            {"notice": 0.65, "brace": 1.35, "act": 1.62, "end": 3.35},
        )
        if mrig is not None and t >= 2.10:
            poke_models.pose_pokemon_rig(
                mrig, t, "mega_shatter",
                {"notice": 2.00, "brace": 2.15, "act": 2.30, "end": 3.45},
            )

        # Layer subtle organic anticipation crouch, effort squash, and cheerful victory double-hop
        # on grounded behaviors without disturbing custom teleport/dig/inflate transforms
        if beh not in ("dig", "transform_press", "inflate_bounce", "sleep_tank", "explode", "phase_through", "teleport_top"):
            # Subtle breathing + wind-up crouch (1.25..1.65) + recoil stretch (1.65..2.05)
            crouch = math.exp(-((t - 1.48) / 0.18) ** 2) * 0.08
            stretch = math.exp(-((t - 1.76) / 0.16) ** 2) * 0.07
            idle_b = 0.018 * math.sin(t * 3.4)
            sx_b = 1.0 + crouch * 0.7 - stretch * 0.5 - idle_b * 0.4
            sz_b = 1.0 - crouch + stretch + idle_b
            active_obj = mega_poke if (beh == "mega_shatter" and mega_poke is not None and t >= 2.15) else poke
            active_obj.scale = (
                active_obj.scale[0] * sx_b,
                active_obj.scale[1] * sx_b,
                active_obj.scale[2] * sz_b,
            )
            # Playful victory double-hop once the press is defeated (t > 3.65)
            if t > 3.65 and active_obj.location[2] > -5.0:
                tv = t - 3.65
                hop = 0.0
                if tv < 0.42:
                    hop = math.sin(tv / 0.42 * math.pi) * 0.13
                elif 0.52 < tv < 0.90:
                    hop = math.sin((tv - 0.52) / 0.38 * math.pi) * 0.10
                active_obj.location = (active_obj.location[0], active_obj.location[1], active_obj.location[2] + hop)

        # Subtle cinematic camera push-in during the press climax + crisp impact shake
        zoom_u = math.exp(-((t - 2.35) / 1.05) ** 2)
        cam.data.lens = 46.0 + 4.5 * zoom_u
        if shake > 0.001:
            cam.location = (
                cam_base[0] + math.sin(t * 68) * shake,
                cam_base[1],
                cam_base[2] + math.cos(t * 61) * shake,
            )
        else:
            cam.location = cam_base

    bpy.app.handlers.frame_change_pre.clear()
    bpy.app.handlers.frame_change_pre.append(apply)
    apply(bpy.context.scene)

    # Rich ability-synced procedural sound design
    ev = [
        {"t": 0.10, "kind": "hydraulic", "intensity": 0.55},
        {"t": 0.95, "kind": "hydraulic", "intensity": 0.60},
    ]
    if beh == "dig":
        ev += [{"t": 1.52, "kind": "whoosh", "intensity": 0.65}, {"t": 1.92, "kind": "thud", "intensity": 0.95},
               {"t": 1.94, "kind": "metal", "intensity": 0.75, "pitch": 240}, {"t": 3.38, "kind": "pop", "intensity": 0.85}]
    elif beh == "transform_press":
        ev += [{"t": 1.65, "kind": "squish", "intensity": 0.9}, {"t": 2.36, "kind": "pop", "intensity": 0.95},
               {"t": 2.45, "kind": "hydraulic", "intensity": 0.75, "pitch": 95}, {"t": 2.95, "kind": "whoosh", "intensity": 0.75}]
    elif beh == "explode":
        ev += [{"t": 1.60, "kind": "zap", "intensity": 0.65}, {"t": 2.15, "kind": "boom", "intensity": 1.0},
               {"t": 2.18, "kind": "shatter", "intensity": 0.9}, {"t": 2.22, "kind": "metal", "intensity": 0.7, "pitch": 340}]
    elif beh == "phase_through":
        ev += [{"t": 1.68, "kind": "psychic", "intensity": 0.75, "pitch": 180}, {"t": 2.18, "kind": "metal", "intensity": 0.85, "pitch": 220},
               {"t": 2.20, "kind": "thud", "intensity": 0.85}, {"t": 2.60, "kind": "teleport", "intensity": 0.65, "pitch": 420}]
    elif beh == "thunderbolt":
        ev += [{"t": 1.56, "kind": "zap", "intensity": 1.0}, {"t": 2.05, "kind": "zap", "intensity": 0.95, "pitch": 160},
               {"t": 2.55, "kind": "zap", "intensity": 0.9}, {"t": 3.05, "kind": "boom", "intensity": 0.75}]
    elif beh == "inflate_bounce":
        ev += [{"t": 1.55, "kind": "whoosh", "intensity": 0.7}, {"t": 2.15, "kind": "rubber", "intensity": 1.0},
               {"t": 2.25, "kind": "pop", "intensity": 0.9}, {"t": 2.30, "kind": "whoosh", "intensity": 0.85}]
    elif beh == "magnet_repel":
        ev += [{"t": 1.55, "kind": "psychic", "intensity": 0.85, "pitch": 280}, {"t": 2.20, "kind": "zap", "intensity": 0.7},
               {"t": 3.00, "kind": "whoosh", "intensity": 0.85}]
    elif beh == "melt_press":
        ev += [{"t": 1.56, "kind": "flame", "intensity": 1.0}, {"t": 2.35, "kind": "flame", "intensity": 0.9},
               {"t": 2.85, "kind": "squish", "intensity": 0.65}]
    elif beh == "water_blast":
        ev += [{"t": 1.56, "kind": "splash", "intensity": 1.0}, {"t": 2.05, "kind": "pour", "intensity": 0.95},
               {"t": 2.75, "kind": "whoosh", "intensity": 0.9}]
    elif beh == "solar_blast":
        ev += [{"t": 1.56, "kind": "psychic", "intensity": 0.9, "pitch": 360}, {"t": 2.10, "kind": "flame", "intensity": 0.85},
               {"t": 2.75, "kind": "boom", "intensity": 0.8}]
    elif beh == "freeze_press":
        ev += [{"t": 1.56, "kind": "freeze", "intensity": 1.0}, {"t": 2.15, "kind": "freeze", "intensity": 0.85, "pitch": 2200},
               {"t": 2.45, "kind": "crack", "intensity": 0.8}, {"t": 2.85, "kind": "metal", "intensity": 0.6, "pitch": 380}]
    elif beh == "teleport_top":
        ev += [{"t": 1.56, "kind": "teleport", "intensity": 0.95}, {"t": 1.85, "kind": "thud", "intensity": 0.95},
               {"t": 1.86, "kind": "metal", "intensity": 0.8, "pitch": 220}, {"t": 2.40, "kind": "teleport", "intensity": 0.9, "pitch": 460}]
    elif beh == "counter_launch":
        ev += [{"t": 1.55, "kind": "rubber", "intensity": 0.85}, {"t": 1.95, "kind": "psychic", "intensity": 0.8, "pitch": 320},
               {"t": 2.45, "kind": "boom", "intensity": 1.0}, {"t": 2.48, "kind": "whoosh", "intensity": 1.0}]
    elif beh == "sleep_tank":
        ev += [{"t": 1.56, "kind": "thud", "intensity": 0.9}, {"t": 2.10, "kind": "metal", "intensity": 0.75, "pitch": 320},
               {"t": 2.65, "kind": "crack", "intensity": 0.9}, {"t": 3.05, "kind": "boom", "intensity": 0.95},
               {"t": 3.12, "kind": "metal", "intensity": 0.85, "pitch": 260}]
    else:  # shatter & mega_shatter finales
        ev += [{"t": 1.56, "kind": "psychic" if beh != "iron_shatter" else "metal", "intensity": 0.95},
               {"t": 2.15, "kind": "teleport" if beh == "mega_shatter" else "crack", "intensity": 1.0},
               {"t": 2.65, "kind": "metal", "intensity": 0.8, "pitch": 520},
               {"t": 3.00, "kind": "boom", "intensity": 1.0}, {"t": 3.02, "kind": "shatter", "intensity": 1.0},
               {"t": 3.08, "kind": "metal", "intensity": 0.9, "pitch": 440}]

    return {"track": [], "events": ev}
