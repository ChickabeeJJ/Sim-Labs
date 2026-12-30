"""Real 3D Pokémon model importer & normalizer for Blender 4.5+ (all 1,025 Pokémon).

Downloads and caches optimized `.glb` 3D Pokémon models from the MIT-licensed
`Pokemon-3D-api/assets` repository (971+ direct `.glb` models across Gen 1–9 plus 56 Mega
Evolutions, automatically checking upstream for any newly added Gen 8/9 models), imports them
via `bpy.ops.import_scene.gltf`, normalizes scale & ground placement so every Pokémon's feet
rest cleanly on `z = loc[2]` facing the camera, and activates built-in idle/battle animations
when present.

If a requested Gen 8/9 Dex ID does not yet have an upstream `.glb`, falls back gracefully to a
3D beveled acrylic figurine textured with PokeAPI's official high-res artwork PNG.
"""
from __future__ import annotations

import functools
import json
import os
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
INDEX_PATH = ROOT / "assets" / "pokemon_3d_index.json"
CACHE_DIR = ROOT / "work" / "pokemon_glb_cache"
GLB_BASE = "https://raw.githubusercontent.com/Pokemon-3D-api/assets/main/"
ART_URL = "https://raw.githubusercontent.com/PokeAPI/sprites/master/sprites/pokemon/other/official-artwork/{}.png"


@functools.lru_cache(maxsize=1)
def load_index() -> dict:
    return json.loads(INDEX_PATH.read_text(encoding="utf-8"))


def pokemon_meta(pid: int) -> dict:
    idx = load_index()
    return idx[str(int(pid))]


def all_glb_ids() -> list[int]:
    """All National Dex IDs (1..1025) with a verified real 3D .glb model."""
    return [int(k) for k, v in load_index().items() if v.get("glb")]


def all_mega_ids() -> list[int]:
    """All National Dex IDs with a Mega Evolution .glb model."""
    return [int(k) for k, v in load_index().items() if v.get("mega")]


def _download(url: str, dst: Path) -> bool:
    if dst.exists() and dst.stat().st_size > 1000:
        return True
    dst.parent.mkdir(parents=True, exist_ok=True)
    tmp = dst.with_suffix(dst.suffix + ".tmp")
    for attempt in range(3):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "sim-labs-bot/1.0"})
            with urllib.request.urlopen(req, timeout=60) as r:
                data = r.read()
            if len(data) > 500:
                tmp.write_bytes(data)
                tmp.replace(dst)
                return True
        except urllib.error.HTTPError as e:
            if e.code == 404:
                return False
        except Exception:
            pass
    tmp.unlink(missing_ok=True)
    return False


def fetch_glb(pid: int, mega: bool = False) -> Path | None:
    """Download and cache the real `.glb` 3D model for National Dex ID `pid` (1..1025)."""
    info = pokemon_meta(pid)
    rel = info.get("mega") if mega else info.get("glb")
    if not rel and not mega:
        # Check upstream in case a previously missing Gen 8/9 model has since been added
        rel = f"models/opt/regular/{pid}.glb"
    if not rel:
        return None
    tag = f"{pid}_mega.glb" if mega else f"{pid}.glb"
    dst = CACHE_DIR / tag
    if _download(GLB_BASE + rel, dst):
        return dst
    return None


def _pick_best_action(new_actions):
    """Only pick calm looping idle/wait animations (never erratic jump/dizzy/attack clips)."""
    if not new_actions:
        return None
    bad = ("dizzy", "jump", "fall", "faint", "damage", "attack", "walk", "run", "sleep")
    prefs = ("battlewait", "defaultwait", "wait", "idle")
    for key in prefs:
        for act in new_actions:
            nm = act.name.lower()
            if key in nm and not any(b in nm for b in bad):
                return act
    return None


def _is_dummy_helper(o) -> bool:
    """Pokemon-3D-api GLBs often include an unparented invisible 'Icosphere' origin helper
    spanning [-1, 1] which would skew bounding boxes and make Pokemon hover if kept."""
    if o.type != "MESH":
        return False
    nm = o.name.lower()
    if nm.startswith("icosphere") and o.parent is None and not o.modifiers:
        return True
    # Also detect tiny/empty invisible placeholder spheres with 0 materials or transparent-only
    if nm in ("sphere", "cube", "plane") and o.parent is None and len(o.data.materials) == 0:
        return True
    return False


def _world_bbox(objs):
    import bpy
    from mathutils import Vector

    bpy.context.view_layer.update()
    dg = bpy.context.evaluated_depsgraph_get()
    xs, ys, zs = [], [], []
    for o in objs:
        if o.type != "MESH":
            continue
        eo = o.evaluated_get(dg)
        me = eo.to_mesh()
        if len(me.vertices) > 0:
            mw = eo.matrix_world
            step = max(1, len(me.vertices) // 6000)
            for i in range(0, len(me.vertices), step):
                w = mw @ me.vertices[i].co
                xs.append(w.x); ys.append(w.y); zs.append(w.z)
        eo.to_mesh_clear()
    if not xs:
        return Vector((-0.2, -0.2, 0.0)), Vector((0.2, 0.2, 0.4))
    return Vector((min(xs), min(ys), min(zs))), Vector((max(xs), max(ys), max(zs)))


def _build_artwork_figurine(pid: int, loc, target_h: float):
    """Graceful fallback for the ~5% of Gen 8/9 Pokémon without an upstream GLB yet:
    a crisp 3D glossy standee figurine textured with PokeAPI official artwork."""
    import bpy
    from simlab.three_d import bl

    art_path = CACHE_DIR / "art" / f"{pid}.png"
    _download(ART_URL.format(pid), art_path)

    root = bpy.data.objects.new(f"poke_art_{pid}", None)
    root.location = loc
    bpy.context.scene.collection.objects.link(root)

    bpy.ops.mesh.primitive_plane_add(size=1.0, location=(0, 0, target_h * 0.52))
    card = bpy.context.active_object
    card.name = f"poke_card_{pid}"
    card.rotation_euler = (1.5707963, 0, 0)
    card.scale = (target_h, target_h, 1.0)
    card.parent = root

    m = bpy.data.materials.new(f"art_mat_{pid}")
    m.use_nodes = True
    nt = m.node_tree
    bsdf = nt.nodes.get("Principled BSDF")
    tex = nt.nodes.new("ShaderNodeTexImage")
    if art_path.exists():
        tex.image = bpy.data.images.load(str(art_path))
    nt.links.new(tex.outputs["Color"], bsdf.inputs["Base Color"])
    nt.links.new(tex.outputs["Alpha"], bsdf.inputs["Alpha"])
    bl._inp(bsdf, "Roughness", 0.25)
    bl.assign(card, m)
    return root, {"meshes": [card], "height": target_h, "source": "pokeapi_art"}


def import_pokemon(pid: int, loc=(0, 0, 0), target_h=0.64, max_w=0.84, mega=False, name_prefix="poke"):
    """Import a real 3D Pokémon `.glb` model, normalize its scale & ground contact so its feet
    sit flush on `loc` facing `-Y` (towards the studio camera), and return `(anim_root, info)`.
    """
    import bpy

    glb_path = fetch_glb(pid, mega=mega)
    if glb_path is None:
        return _build_artwork_figurine(pid, loc, target_h)

    before_objs = set(bpy.context.scene.objects)
    before_acts = set(bpy.data.actions)
    bpy.ops.import_scene.gltf(filepath=str(glb_path))
    imported = [o for o in bpy.context.scene.objects if o not in before_objs]
    new_acts = [a for a in bpy.data.actions if a not in before_acts]

    # Remove dummy unparented Icosphere bounding helpers so feet ground accurately!
    kept = []
    for o in imported:
        if _is_dummy_helper(o):
            bpy.data.objects.remove(o, do_unlink=True)
        else:
            kept.append(o)
    imported = kept

    # Clear erratic playback actions while PRESERVING each GLB's upright frame-1 root/pose
    # orientation (many GLBs store their Y-up -> Z-up 90-deg alignment on root/origin pose bones!).
    arms = [o for o in imported if o.type == "ARMATURE"]
    for o in imported:
        if o.animation_data:
            o.animation_data_clear()
    for arm in arms:
        for pb in arm.pose.bones:
            if pb.rotation_mode != "QUATERNION":
                q = pb.rotation_euler.to_quaternion()
                pb.rotation_mode = "QUATERNION"
                pb.rotation_quaternion = q

    # Normalize materials slightly so Sketchfab textures stay bright & crisp in Cycles AgX
    meshes = [o for o in imported if o.type == "MESH"]
    for o in meshes:
        for slot in o.material_slots:
            mat = slot.material
            if not mat or not mat.use_nodes:
                continue
            bsdf = next((n for n in mat.node_tree.nodes if n.type == "BSDF_PRINCIPLED"), None)
            if bsdf:
                if "Metallic" in bsdf.inputs and not bsdf.inputs["Metallic"].is_linked:
                    if bsdf.inputs["Metallic"].default_value > 0.7:
                        bsdf.inputs["Metallic"].default_value = 0.25
                if "Roughness" in bsdf.inputs and not bsdf.inputs["Roughness"].is_linked:
                    bsdf.inputs["Roughness"].default_value = max(0.28, min(0.75, bsdf.inputs["Roughness"].default_value))

    # Build clean 2-level hierarchy:
    #   anim_root (at `loc`, scale=(1,1,1), pivot at Pokémon's feet center!)
    #     └── norm_holder (normalized scale + centering offset)
    #           └── imported GLB top-level roots
    anim_root = bpy.data.objects.new(f"{name_prefix}_{pid}{'_mega' if mega else ''}", None)
    anim_root.location = loc
    bpy.context.scene.collection.objects.link(anim_root)

    norm_holder = bpy.data.objects.new(f"{name_prefix}_norm_{pid}", None)
    norm_holder.parent = anim_root
    bpy.context.scene.collection.objects.link(norm_holder)

    top_roots = [o for o in imported if o.parent is None]
    for r in top_roots:
        r.parent = norm_holder

    # Pass 1: measure unscaled bounds and compute exact uniform scale
    mn1, mx1 = _world_bbox(meshes)
    sz1 = mx1 - mn1
    h1 = max(sz1.z, 1e-4)
    w1 = max(sz1.x, sz1.y, 1e-4)
    sc = min(target_h / h1, max_w / w1)
    norm_holder.scale = (sc, sc, sc)

    # Pass 2: measure scaled bounds in world space and snap bottom-center EXACTLY to `loc`!
    mn2, mx2 = _world_bbox(meshes)
    cx2 = (mn2.x + mx2.x) * 0.5
    cy2 = (mn2.y + mx2.y) * 0.5
    norm_holder.location = (
        norm_holder.location.x + (loc[0] - cx2),
        norm_holder.location.y + (loc[1] - cy2),
        norm_holder.location.z + (loc[2] - mn2.z),
    )
    bpy.context.view_layer.update()
    final_h = float(mx2.z - mn2.z)
    final_w = float(max(mx2.x - mn2.x, mx2.y - mn2.y))
    rig = build_rig_map(arms)
    return anim_root, {
        "meshes": meshes,
        "armatures": arms,
        "rig": rig,
        "height": final_h,
        "width": final_w,
        "source": "glb",
        "glb": str(glb_path),
    }


# ------------------------------------------------------------------ Universal Skeletal Rig Animator
def _clean_bone_name(name: str) -> str:
    """Strip numeric prefixes/suffixes (e.g. '015 LArm' -> 'larm', 'Spine1_40' -> 'spine1')."""
    import re
    s = name.lower().strip()
    s = re.sub(r"^\d+\s+", "", s)
    s = re.sub(r"_\d+$", "", s)
    s = re.sub(r"\.\d+$", "", s)
    return s


def build_rig_map(arms) -> dict:
    """Classify semantic bone roles across any Pokemon GLB armature and precompute each
    bone's posed world rotation matrix and base quaternion so world-space animation works
    identically on all 971+ models regardless of their internal bone axis convention."""
    import bpy
    import re

    roles = {
        "waist": [], "spine": [], "neck": [], "head": [], "jaw": [],
        "l_shoulder": [], "r_shoulder": [],
        "l_arm": [], "r_arm": [],
        "l_forearm": [], "r_forearm": [],
        "l_ear": [], "r_ear": [],
        "l_wing": [], "r_wing": [],
        "tail": [],
        "l_thigh": [], "r_thigh": [],
        "l_leg": [], "r_leg": [],
    }
    if not arms:
        return roles

    bpy.context.view_layer.update()
    for arm in arms:
        arm_mw = arm.matrix_world.copy()
        for pb in arm.pose.bones:
            bn = _clean_bone_name(pb.name)
            if any(skip in bn for skip in ("end", "pt_", "skin", "rootjoint", "origin", "finger", "toe", "eyelid")):
                continue
            rest_world = (arm_mw @ pb.matrix).to_3x3().normalized()
            base_q = pb.rotation_quaternion.copy()
            entry = (arm, pb, rest_world, rest_world.inverted(), base_q)

            if bn in ("waist", "pelvis", "hips"):
                roles["waist"].append(entry)
            elif bn.startswith("spine"):
                roles["spine"].append(entry)
            elif bn.startswith("neck") or bn == "pg_neck":
                roles["neck"].append(entry)
            elif bn == "head":
                roles["head"].append(entry)
            elif bn in ("jaw", "mouth"):
                roles["jaw"].append(entry)
            elif re.match(r"^(l_?shoulder|shoulder_?l|left_?shoulder)", bn):
                roles["l_shoulder"].append(entry)
            elif re.match(r"^(r_?shoulder|shoulder_?r|right_?shoulder)", bn):
                roles["r_shoulder"].append(entry)
            elif re.match(r"^(l_?(upper)?arm|arm_?l|left_?(upper)?arm)", bn):
                roles["l_arm"].append(entry)
            elif re.match(r"^(r_?(upper)?arm|arm_?r|right_?(upper)?arm)", bn):
                roles["r_arm"].append(entry)
            elif re.match(r"^(l_?forearm|forearm_?l|left_?forearm)", bn):
                roles["l_forearm"].append(entry)
            elif re.match(r"^(r_?forearm|forearm_?r|right_?forearm)", bn):
                roles["r_forearm"].append(entry)
            elif re.match(r"^(l_?ear|ear_?l|left_?ear)", bn):
                roles["l_ear"].append(entry)
            elif re.match(r"^(r_?ear|ear_?r|right_?ear)", bn):
                roles["r_ear"].append(entry)
            elif re.match(r"^(l_?wing|wing_?l|lfeeler1$|lfeeler[a-z]?1$)", bn):
                roles["l_wing"].append(entry)
            elif re.match(r"^(r_?wing|wing_?r|rfeeler1$|rfeeler[a-z]?1$)", bn):
                roles["r_wing"].append(entry)
            elif re.match(r"^tail[1-4]?$", bn):
                roles["tail"].append(entry)
            elif re.match(r"^(l_?thigh|thigh_?l|left_?thigh)", bn):
                roles["l_thigh"].append(entry)
            elif re.match(r"^(r_?thigh|thigh_?r|right_?thigh)", bn):
                roles["r_thigh"].append(entry)
            elif re.match(r"^(l_?leg|leg_?l|left_?leg)", bn):
                roles["l_leg"].append(entry)
            elif re.match(r"^(r_?leg|leg_?r|right_?leg)", bn):
                roles["r_leg"].append(entry)

    # Sort multi-segment chains so spine/tail/neck distribute angles cleanly
    for k in ("spine", "neck", "tail"):
        roles[k].sort(key=lambda e: e[1].name)
    return roles


def _set_world_rot(entry, rx_deg: float = 0.0, ry_deg: float = 0.0, rz_deg: float = 0.0):
    """Apply a world-space Euler (XYZ, degrees) rotation delta on top of a bone's base pose.

    World axes in our studio (Pokemon faces -Y toward camera):
      rx < 0 : look UP / arch back       | rx > 0 : look DOWN / lean forward / open jaw
      ry < 0 : raise Left side (+X -> +Z)| ry > 0 : raise Right side (-X -> +Z)
      rz < 0 : swing Left arm forward    | rz > 0 : swing Right arm forward / turn left
    """
    import math
    from mathutils import Euler
    _, pb, rw, rw_inv, base_q = entry
    m_world = Euler((math.radians(rx_deg), math.radians(ry_deg), math.radians(rz_deg)), "XYZ").to_matrix()
    m_local = rw_inv @ m_world @ rw
    pb.rotation_quaternion = base_q @ m_local.to_quaternion()


def _smoothstep(u: float) -> float:
    u = max(0.0, min(1.0, u))
    return u * u * (3.0 - 2.0 * u)


def pose_pokemon_rig(rig: dict, t: float, behavior: str, phase_t: dict | None = None):
    """Update all semantic bones of a rigged Pokemon at time `t` (seconds) for an expressive
    Blendy Craft / Kawaken-style hydraulic press performance:
      - Alive breathing, ear twitches, and tail sway throughout
      - Notice & look UP at the descending hydraulic press
      - Dramatic crouch / wind-up OR two-arms-raised Golem-style brace against steel
      - Wide jaw roar + arm thrust + wing flare during ability release
      - Energetic victory cheer / arm pump / playful head tilt afterward
    """
    import math

    if not rig:
        return
    pt = phase_t or {}
    t_notice = pt.get("notice", 0.72)
    t_brace = pt.get("brace", 1.55)
    t_act = pt.get("act", 2.05)
    t_end = pt.get("end", 3.65)

    # Smooth beat envelopes (0..1)
    notice = _smoothstep((t - t_notice) / 0.45) * (1.0 - _smoothstep((t - t_end) / 0.45))
    windup = _smoothstep((t - t_brace) / 0.35) * (1.0 - _smoothstep((t - t_act) / 0.22))
    action = _smoothstep((t - t_act) / 0.22) * (1.0 - _smoothstep((t - t_end) / 0.35))
    victory = _smoothstep((t - (t_end + 0.15)) / 0.40)

    # Base alive idle oscillations
    breath = math.sin(t * 3.4)
    tail_wave = math.sin(t * 4.8)
    ear_flick = math.sin(t * 6.5) * (0.35 + 0.65 * (action + victory))
    tremble = math.sin(t * 42.0) * action  # high-frequency effort strain!

    # Default pose targets (world degrees) — keep waist/feet planted, animate upper body cleanly!
    head_rx = -20.0 * notice + 3.0 * breath * 0.4
    head_ry = 0.0
    head_rz = 5.0 * math.sin(t * 2.1) * (1.0 - action)
    spine_rx = 2.0 * breath
    spine_ry = 0.0
    spine_rz = 2.5 * math.sin(t * 1.7) * (1.0 - action)
    jaw_rx = 0.0
    # Arms: raise > 0 lifts arm UP toward press; fwd > 0 swings arm FORWARD toward camera
    l_raise, r_raise = 6.0 * breath, 6.0 * breath
    l_fwd, r_fwd = 6.0, 6.0
    l_fore, r_fore = 0.0, 0.0
    wing_flap = 10.0 * math.sin(t * 3.8)

    # Customize performance by ability archetype!
    if behavior in ("iron_shatter", "mega_shatter", "counter_launch"):
        # Blendy Craft Golem / Tank brace -> explosive counter-push!
        spine_rx += 8.0 * windup - 6.0 * action + 2.0 * tremble
        head_rx = -24.0 * max(notice, action) - 6.0 * windup
        jaw_rx = 22.0 * max(windup * 0.7, action)
        l_raise = 55.0 * windup + 66.0 * action + 4.0 * tremble
        r_raise = 55.0 * windup + 66.0 * action - 4.0 * tremble
        l_fwd = 18.0 * windup + 30.0 * action
        r_fwd = 18.0 * windup + 30.0 * action
        l_fore = 24.0 * max(windup, action)
        r_fore = 24.0 * max(windup, action)
        wing_flap = 26.0 * math.sin(t * 14.0) * action + 18.0 * action

    elif behavior in ("thunderbolt", "melt_press", "freeze_press", "water_blast", "solar_blast", "psychic_shatter", "hyper_shatter", "magnet_repel"):
        # Charge crouch -> explosive upward energy blast (head looks UP, arms thrust, jaw wide open!)
        spine_rx += 10.0 * windup - 8.0 * action + 2.0 * tremble
        head_rx = -18.0 * notice + 6.0 * windup - 26.0 * action
        jaw_rx = 26.0 * action + 8.0 * windup
        l_raise = -12.0 * windup + 52.0 * action + 5.0 * tremble
        r_raise = -12.0 * windup + 52.0 * action - 5.0 * tremble
        l_fwd = -14.0 * windup + 34.0 * action
        r_fwd = -14.0 * windup + 34.0 * action
        l_fore = 18.0 * action
        r_fore = 18.0 * action
        wing_flap = 30.0 * math.sin(t * 14.0) * action + 20.0 * action

    elif behavior in ("phase_through", "teleport_top"):
        # Mischievous Gengar / Abra dodge -> cheeky grin & arm-wave on top of press!
        head_ry = 14.0 * math.sin(t * 3.2) * (notice + victory)
        head_rx = -22.0 * notice * (1.0 - action) + 6.0 * victory
        spine_rx += 8.0 * windup - 5.0 * action
        jaw_rx = 16.0 * max(action, victory * 0.6)
        l_raise = 40.0 * action + 24.0 * windup
        r_raise = 40.0 * action + 24.0 * windup
        l_fwd = 22.0 * action
        r_fwd = 22.0 * action

    elif behavior == "dig":
        # Rapid alternating paw-digging cycle leaning slightly forward!
        dig_cycle = math.sin(t * 28.0) * max(windup, action)
        spine_rx += 14.0 * max(windup, action)
        head_rx = -18.0 * notice * (1.0 - windup) + 14.0 * max(windup, action)
        l_raise = 28.0 * dig_cycle
        r_raise = -28.0 * dig_cycle
        l_fwd = 38.0 * max(windup, action) + 22.0 * dig_cycle
        r_fwd = 38.0 * max(windup, action) - 22.0 * dig_cycle

    elif behavior in ("inflate_bounce", "transform_press", "explode"):
        # Brace hard -> dramatic puff/swell/blast recoil
        spine_rx += 8.0 * windup - 7.0 * action
        head_rx = -22.0 * max(notice, action)
        jaw_rx = 24.0 * action
        l_raise = 50.0 * max(windup, action)
        r_raise = 50.0 * max(windup, action)
        l_fwd = 20.0 * action
        r_fwd = 20.0 * action

    elif behavior == "sleep_tank":
        # Unbothered sleepy sway (Snorlax / Slaking) — lazy slow head bob!
        head_rx = 12.0 + 5.0 * math.sin(t * 2.2)
        head_ry = 8.0 * math.sin(t * 1.4)
        spine_rx = 3.0 * math.sin(t * 2.0)
        l_raise = -6.0 + 4.0 * math.sin(t * 2.0)
        r_raise = -6.0 + 4.0 * math.sin(t * 2.0)

    # Victory celebration overlay (playful arm pumps, proud chest, cheerful head nod!)
    if victory > 0.01 and behavior != "sleep_tank":
        cheer = math.sin((t - t_end) * 9.5)
        l_raise = l_raise * (1.0 - victory) + (46.0 + 18.0 * cheer) * victory
        r_raise = r_raise * (1.0 - victory) + (46.0 - 18.0 * cheer) * victory
        l_fwd = l_fwd * (1.0 - victory) + 18.0 * victory
        r_fwd = r_fwd * (1.0 - victory) + 18.0 * victory
        head_rx = head_rx * (1.0 - victory) + (-6.0 + 6.0 * cheer) * victory
        head_ry = head_ry * (1.0 - victory) + (10.0 * math.sin((t - t_end) * 4.5)) * victory
        spine_rx = spine_rx * (1.0 - victory) + (-4.0 + 3.0 * cheer) * victory
        jaw_rx = jaw_rx * (1.0 - victory) + (12.0 * max(0.0, cheer)) * victory
        wing_flap += 18.0 * cheer * victory

    # Keep Waist/Hips upright (only subtle Z yaw sway, NEVER rx/ry pitch that lifts feet off the anvil!)
    for e in rig["waist"]:
        _set_world_rot(e, rx_deg=0.0, ry_deg=0.0, rz_deg=spine_rz * 0.45)

    n_sp = max(1, len(rig["spine"]))
    for e in rig["spine"]:
        w = 0.85 / n_sp
        _set_world_rot(e, rx_deg=spine_rx * w, ry_deg=spine_ry * w, rz_deg=spine_rz * w * 0.5)

    n_nk = len(rig["neck"])
    for e in rig["neck"]:
        _set_world_rot(e, rx_deg=head_rx * (0.45 / max(1, n_nk)), ry_deg=head_ry * (0.35 / max(1, n_nk)), rz_deg=head_rz * 0.3)

    for e in rig["head"]:
        factor = 0.55 if n_nk > 0 else 1.0
        _set_world_rot(e, rx_deg=head_rx * factor, ry_deg=head_ry * factor, rz_deg=head_rz * factor)

    for e in rig["jaw"]:
        _set_world_rot(e, rx_deg=jaw_rx)

    # Shoulders get 35% of arm raise, upper arms get 65%
    for e in rig["l_shoulder"]:
        _set_world_rot(e, ry_deg=-l_raise * 0.35, rz_deg=-l_fwd * 0.30)
    for e in rig["r_shoulder"]:
        _set_world_rot(e, ry_deg=+r_raise * 0.35, rz_deg=+r_fwd * 0.30)

    for e in rig["l_arm"]:
        _set_world_rot(e, ry_deg=-l_raise * 0.65, rz_deg=-l_fwd * 0.70)
    for e in rig["r_arm"]:
        _set_world_rot(e, ry_deg=+r_raise * 0.65, rz_deg=+r_fwd * 0.70)

    for e in rig["l_forearm"]:
        _set_world_rot(e, ry_deg=-l_fore * 0.6, rz_deg=-l_fore * 0.5)
    for e in rig["r_forearm"]:
        _set_world_rot(e, ry_deg=+r_fore * 0.6, rz_deg=+r_fore * 0.5)

    for e in rig["l_ear"]:
        _set_world_rot(e, rx_deg=-10.0 * notice + 8.0 * ear_flick, ry_deg=-12.0 * (notice + victory) - 6.0 * ear_flick)
    for e in rig["r_ear"]:
        _set_world_rot(e, rx_deg=-10.0 * notice - 8.0 * ear_flick, ry_deg=+12.0 * (notice + victory) + 6.0 * ear_flick)

    for e in rig["l_wing"]:
        _set_world_rot(e, ry_deg=-wing_flap, rz_deg=-12.0 * action)
    for e in rig["r_wing"]:
        _set_world_rot(e, ry_deg=+wing_flap, rz_deg=+12.0 * action)

    for i, e in enumerate(rig["tail"]):
        phase = t * (5.2 + 4.0 * action) - i * 0.75
        amp = (10.0 + 10.0 * (action + victory)) / (1.0 + 0.3 * i)
        _set_world_rot(e, rx_deg=amp * 0.4 * math.cos(phase), rz_deg=amp * math.sin(phase))

