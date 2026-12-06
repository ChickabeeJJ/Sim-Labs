"""Hourglass neck 1 mm vs 30 mm: the same sand through different necks (particle sim)."""
NAME = "hourglass"
STAGE_FRAMES = 110


def sample_params(rng):
    from simlab.three_d import kit
    sets = [[3, 6, 10, 15, 22], [2, 5, 8, 12, 18, 25], [4, 7, 11, 16, 24]]
    return {"necks": sets[int(rng.integers(len(sets)))], "pal": kit.pal_param(rng), "count": int(rng.choice([4000, 6000, 8000])),
            "sand": str(rng.choice(["#e8c27a", "#f2f2f2", "#ff6b8b", "#59c3ff", "#7ee08a", "#2b2b30"]))}


def plan(P):
    return [{"frames": STAGE_FRAMES, "label": f"{n} mm neck", "sub": "", "neck": n, "i": i} for i, n in enumerate(P["necks"])]


def facts(P):
    return {"stages": [s["label"] for s in plan(P)], "topic": "hourglass"}


def build(P, shot, quality):
    import math
    import bpy
    from simlab.three_d import bl, kit
    pal = kit.setup(P, shot, quality)
    frames = shot["frames"]
    neck = shot["neck"] / 1000 * 2.2          # scaled scene (glass is ~1.6 m tall)
    R, H = 0.42, 0.75
    prof = []
    for i in range(41):
        t = i / 40
        z = -H + 2 * H * t
        rr = neck / 2 + (R - neck / 2) * (abs(z) / H) ** 0.8
        prof.append((rr, z))
    verts, faces, seg = [], [], 64
    for (rr, z) in prof:
        for k in range(seg):
            a = 2 * math.pi * k / seg
            verts.append((rr * math.cos(a), rr * math.sin(a), z + H + 0.05))
    for i in range(len(prof) - 1):
        for k in range(seg):
            a0, a1 = i * seg + k, i * seg + (k + 1) % seg
            faces.append((a0, a1, a1 + seg, a0 + seg))
    me = bpy.data.meshes.new("hg")
    me.from_pydata(verts, [], faces)
    g = bpy.data.objects.new("hourglass", me)
    bpy.context.scene.collection.objects.link(g)
    for p in me.polygons:
        p.use_smooth = True
    gm = bl.material("glass", "#f4f8ff", "glossy", rough=0.02)
    bl._inp(gm.node_tree.nodes.get("Principled BSDF"), "Alpha", 0.14)
    bl.assign(g, gm)
    bl.collider(g, thickness=0.01)
    g.collision.use_culling = False
    cap_m = bl.material("cap", "#6b4a2b", "plastic", rough=.5)
    for z in (0.03, 2 * H + 0.07):
        c = bl.box("cap", (2 * R + 0.15, 2 * R + 0.15, 0.05), (0, 0, z), bevel=0.01)
        bl.assign(c, cap_m)
        bl.collider(c, thickness=0.01)
    # sand: particles emitted (already settled loosely) in the upper bulb
    bpy.ops.mesh.primitive_cone_add(radius1=R * 0.78, radius2=neck, depth=H * 0.55, location=(0, 0, H + 0.05 + H * 0.5))
    em = bpy.context.active_object
    em.rotation_euler = (3.14159, 0, 0)
    em.show_instancer_for_render = False
    mod = em.modifiers.new("sand", "PARTICLE_SYSTEM")
    ps = mod.particle_system.settings
    ps.count = P["count"]
    ps.frame_start = ps.frame_end = 1
    ps.lifetime = 5000
    ps.emit_from = "VOLUME"
    ps.normal_factor = 0
    ps.physics_type = "NEWTON"
    ps.particle_size = 0.007
    ps.use_size_deflect = True
    ps.render_type = "OBJECT"
    gr = kit.sphere(1.0, (0, 0, -50), "grain", seg=8)
    bl.assign(gr, bl.material("sand", P["sand"], "plastic", rough=.7))
    ps.instance_object = gr
    try:
        ps.use_collision = True
    except Exception:
        pass
    mod.particle_system.point_cache.frame_end = frames
    kit.cam((0.0, -3.8, 0.85), (0, 0, 0.8), lens=46)
    return {"track": [], "events": [{"t": 0.1, "kind": "whoosh", "intensity": 0.2, "gain": 0.4}]}
