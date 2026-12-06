"""10 vs 100 vs 1000 marbles poured into a glass jar (rigid bodies)."""
NAME = "marbles"
STAGE_FRAMES = 96

PALETTES = [
    {"bg": "#d9dbe0", "cols": ["#ff5e78", "#ffb35c", "#ffe066", "#7ee08a", "#59c3ff", "#9b7bff"]},
    {"bg": "#17181d", "cols": ["#ff4d6d", "#ffd166", "#06d6a0", "#118ab2", "#ef476f"]},
    {"bg": "#efe9e1", "cols": ["#d62828", "#f77f00", "#fcbf49", "#003049"]},
    {"bg": "#e6eaf0", "cols": ["#c0c0c8", "#d4af37", "#b87333"]},
]


def sample_params(rng):
    sets = [[1, 10, 100, 500, 1000], [1, 5, 50, 250, 1000], [1, 10, 50, 250, 750]]
    return {"counts": sets[int(rng.integers(len(sets)))], "palette": int(rng.integers(len(PALETTES))),
            "material": str(rng.choice(["glossy", "metal", "ceramic"])), "jar": str(rng.choice(["cylinder", "box", "bowl"])),
            "size_k": float(rng.uniform(0.8, 1.15)), "drop_h": float(rng.uniform(1.15, 1.6)),
            "spread": float(rng.uniform(0.35, 0.62))}


def plan(P):
    return [{"frames": STAGE_FRAMES, "label": f"{n:,} marble{'s' if n > 1 else ''}", "sub": "", "count": n}
            for n in P["counts"]]


def facts(P):
    return {"counts": P["counts"], "material": P["material"]}


SOUND = {"glossy": "glass", "metal": "metal", "ceramic": "glass"}


def build(P, shot, quality):
    import math
    import random
    import bpy
    from simlab.three_d import bl

    pal = PALETTES[P["palette"]]
    frames = shot["frames"]
    n = shot["count"]
    bl.reset(frames=frames, samples=40, quality=quality)
    dark = pal["bg"] < "#5"
    bl.studio(pal["bg"], light="dramatic" if dark else "soft")
    bl.rb_world(frames, substeps=20, iterations=16)
    floor = bl.box("floor_col", (40, 40, 1), (0, 0, -0.5))
    floor.hide_render = True
    bl.rb_add(floor, "PASSIVE", "BOX", friction=.6)

    glass = bl.material("jar", "#f4f8ff", "glossy", rough=0.03)
    bl._inp(glass.node_tree.nodes.get("Principled BSDF"), "Alpha", 0.16)
    try:
        glass.blend_method = "BLEND"
    except Exception:
        pass
    if P["jar"] == "cylinder":
        bpy.ops.mesh.primitive_cylinder_add(radius=0.5, depth=0.8, location=(0, 0, 0.4), vertices=96)
        jar = bpy.context.active_object
        bpy.ops.object.mode_set(mode="EDIT")
        import bmesh
        bm = bmesh.from_edit_mesh(jar.data)
        top = [f for f in bm.faces if f.normal.z > 0.9]
        bmesh.ops.delete(bm, geom=top, context="FACES")
        bmesh.update_edit_mesh(jar.data)
        bpy.ops.object.mode_set(mode="OBJECT")
    elif P["jar"] == "bowl":
        bpy.ops.mesh.primitive_uv_sphere_add(radius=0.6, segments=64, ring_count=32, location=(0, 0, 0.6))
        jar = bpy.context.active_object
        bpy.ops.object.mode_set(mode="EDIT")
        import bmesh
        bm = bmesh.from_edit_mesh(jar.data)
        top = [f for f in bm.faces if f.calc_center_median().z > 0.05]
        bmesh.ops.delete(bm, geom=top, context="FACES")
        bmesh.update_edit_mesh(jar.data)
        bpy.ops.object.mode_set(mode="OBJECT")
    else:
        bpy.ops.mesh.primitive_cube_add(size=1, location=(0, 0, 0.4))
        jar = bpy.context.active_object
        jar.scale = (0.9, 0.9, 0.8)
        bpy.ops.object.transform_apply(scale=True)
        bpy.ops.object.mode_set(mode="EDIT")
        import bmesh
        bm = bmesh.from_edit_mesh(jar.data)
        top = [f for f in bm.faces if f.normal.z > 0.9]
        bmesh.ops.delete(bm, geom=top, context="FACES")
        bmesh.update_edit_mesh(jar.data)
        bpy.ops.object.mode_set(mode="OBJECT")
    sol = jar.modifiers.new("thick", "SOLIDIFY")
    sol.thickness = 0.025
    sol.offset = 1
    bpy.context.view_layer.objects.active = jar
    bpy.ops.object.modifier_apply(modifier="thick")
    bl.smooth(jar)
    bl.assign(jar, glass)
    bl.rb_add(jar, "PASSIVE", "MESH", friction=.4, margin=0.002)

    # marble size so the biggest stage fills the jar about half way
    # size so each stage fills about 40% of the jar
    r = min(0.16, max(0.02, (0.13 / n / 4.19) ** (1 / 3) * P.get("size_k", 1.0)))
    bpy.ops.mesh.primitive_uv_sphere_add(radius=r, segments=24, ring_count=12, location=(0, 0, -5))
    proto = bpy.context.active_object
    bl.smooth(proto)
    bl.assign(proto, bl.material("marble", "#ffffff", P["material"], use_object_color=True))
    bl.rb_add(proto, "ACTIVE", "SPHERE", mass=max(0.01, 2500 * 4.19 * r ** 3), friction=.3, bounce=.35, margin=0.0005)
    rnd = random.Random(n)
    cols = pal["cols"]
    objs = []
    step = 2.25 * r
    side = max(1, int(P.get("spread", 0.62) / step))
    k = 0
    while k < n:
        layer = k // (side * side)
        idx = k % (side * side)
        i, j = idx // side, idx % side
        x = (i - (side - 1) / 2) * step + rnd.uniform(-.002, .002)
        y = (j - (side - 1) / 2) * step + rnd.uniform(-.002, .002)
        z = P.get("drop_h", 1.25) + layer * step
        o = proto if not objs else bl.rb_clone(proto, f"m{k}", (x, y, z))
        if o is proto:
            o.location = (x, y, z)
        # colour follows drop order along the palette (a smooth gradient, not random)
        f = k / max(1, n - 1) * (len(cols) - 1)
        a_, b_ = int(f), min(int(f) + 1, len(cols) - 1)
        ca, cb = bl.hex_rgba(cols[a_]), bl.hex_rgba(cols[b_])
        o.color = tuple(ca[q] * (1 - (f - a_)) + cb[q] * (f - a_) for q in range(3)) + (1,)
        objs.append(o)
        k += 1
    top = 1.25 + (n // (side * side)) * step
    bl.camera((0.3, -3.9, 1.9), (0, 0, 0.55), lens=46)
    # every marble that lands makes its own soft clink (pitched by size), never one big hit
    return {"track": objs, "sound": SOUND[P["material"]], "events": [], "threshold": 0.7, "max_per_frame": 12,
            "impact_gain": 0.5}
