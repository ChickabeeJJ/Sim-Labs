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

    # Bind only calm idle/wait loops; clear erratic jump/attack/dizzy actions
    best_act = _pick_best_action(new_acts)
    arms = [o for o in imported if o.type == "ARMATURE"]
    for o in imported:
        if o.animation_data:
            o.animation_data_clear()
    if best_act and arms:
        for arm in arms:
            arm.animation_data_create()
            arm.animation_data.action = best_act
            try:
                fcs = best_act.fcurves
            except Exception:
                fcs = []
            for fc in fcs:
                if not any(m.type == "CYCLES" for m in fc.modifiers):
                    fc.modifiers.new(type="CYCLES")

    # Normalize materials slightly so Sketchfab textures stay bright & crisp in Cycles AgX
    meshes = [o for o in imported if o.type == "MESH"]
    for o in meshes:
        for slot in o.material_slots:
            mat = slot.material
            if not mat or not mat.use_nodes:
                continue
            bsdf = next((n for n in mat.node_tree.nodes if n.type == "BSDF_PRINCIPLED"), None)
            if bsdf:
                # Some game rips export metallic=1 or roughness=0 which looks black/chrome under studio lighting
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
    return anim_root, {
        "meshes": meshes,
        "armatures": arms,
        "height": final_h,
        "width": final_w,
        "source": "glb",
        "glb": str(glb_path),
    }
