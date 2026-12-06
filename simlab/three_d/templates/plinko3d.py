"""A 3D Galton board: 1 vs 1,000 balls bouncing through pegs into bins."""
NAME = "plinko3d"
STAGE_FRAMES = 120


def sample_params(rng):
    from simlab.three_d import kit
    sets = [[1, 10, 30, 80, 160], [1, 5, 20, 60, 140], [2, 10, 40, 90, 180]]
    return {"counts": sets[int(rng.integers(len(sets)))], "pal": kit.pal_param(rng), "rows": int(rng.integers(8, 12)),
            "peg": str(rng.choice(["chrome", "gold", "brushed"]))}


def plan(P):
    return [{"frames": STAGE_FRAMES + min(150, int(n * 0.3)), "label": f"{n:,} ball{'s' if n > 1 else ''}", "sub": "", "count": n, "i": i}
            for i, n in enumerate(P["counts"])]


def facts(P):
    return {"stages": [s["label"] for s in plan(P)], "topic": "galton board"}


def build(P, shot, quality):
    import bpy
    from simlab.three_d import bl, kit
    pal = kit.setup(P, shot, quality)
    bl.rb_world(shot["frames"], substeps=24, iterations=12)
    kit.floor_col()
    rows = P["rows"]
    dx, dz, D = 0.08, 0.072, 0.05
    top = 1.15 + rows * dz
    peg_m = kit.mat_for(pal, 4, "glossy", "peg") if not pal.get("metal") else bl.textured("peg", "gold")
    bpy.ops.mesh.primitive_cylinder_add(radius=0.015, depth=D, vertices=16, location=(0, 0, -9))
    pp = bpy.context.active_object
    pp.rotation_euler = (1.5708, 0, 0)
    bpy.ops.object.transform_apply(rotation=True)
    bl.assign(pp, peg_m)
    pegs = []
    for r in range(rows):
        for k in range(r + 2):
            loc = ((k - (r + 1) / 2) * dx, 0, top - r * dz)
            o = pp if not pegs else bl.link_copy(pp, f"peg{r}_{k}", loc)
            if o is pp:
                o.location = loc
            pegs.append(o)
    for o in pegs:
        bl.rb_add(o, "PASSIVE", "CYLINDER", friction=.2, bounce=.3)
    W = (rows + 3) * dx
    glass = bl.material("glass", "#f4f8ff", "glossy", rough=0.03)
    bl._inp(glass.node_tree.nodes.get("Principled BSDF"), "Alpha", 0.03)
    HH = top + 2.4          # glass and side walls rise above the hopper so nothing can escape
    for y in (-D / 2 - 0.01, D / 2 + 0.01):
        g = bl.box("glass", (W, 0.01, HH), (0, y, HH / 2))
        bl.assign(g, glass)
        if y < 0:
            g.hide_render = True      # front pane: collision only, so nothing fogs the view
        else:
            bl.assign(g, bl.material("back", pal["bg"], "plastic", rough=.6))
        bl.rb_add(g, "PASSIVE", "BOX", friction=.1)
    nb = rows + 2
    bin_m = kit.mat_for(pal, 5, "plastic", "bin")
    for k in range(nb + 1):
        x = (k - nb / 2) * dx
        w = bl.box("div", (0.01, D, 1.0), (x, 0, 0.5))
        bl.assign(w, bin_m)
        bl.rb_add(w, "PASSIVE", "BOX", friction=.2)
    for x in (-W / 2, W / 2):
        w = bl.box("side", (0.02, D + 0.04, HH), (x, 0, HH / 2))
        bl.assign(w, bin_m)
        bl.rb_add(w, "PASSIVE", "BOX")
    # hopper: a V funnel above the pegs feeds everything through one gap at the centre
    import math
    gap = 0.09
    ang = math.radians(32)
    hw = W / 2
    for side in (-1, 1):
        L = (hw - gap / 2) / math.cos(ang)
        fb = bl.box("funnel", (L, D, 0.015), (side * (gap / 2 + L / 2 * math.cos(ang)), 0, top + 0.12 + L / 2 * math.sin(ang)))
        fb.rotation_euler = (0, -side * ang, 0)
        bl.assign(fb, bin_m)
        bl.rb_add(fb, "PASSIVE", "BOX", friction=.05)
    n = shot["count"]
    r = 0.019
    proto = kit.sphere(r, (0, 0, -9), "pb", seg=16)
    bl.assign(proto, bl.material("pb", "#ffffff", "glossy", use_object_color=True))
    bl.rb_add(proto, "ACTIVE", "SPHERE", mass=0.02, friction=.1, bounce=.2, margin=0.0005)
    balls = []
    per_row = max(1, int((W - 0.1) / 0.042))
    cols = pal["cols"]
    base = top + 0.16 + (hw) * math.tan(ang)
    for k in range(n):
        layer, j = divmod(k, per_row)
        loc = ((j - (per_row - 1) / 2) * 0.042 + (0.005 if layer % 2 else -0.005), 0, base + layer * 0.042)
        o = proto if not balls else bl.rb_clone(proto, f"b{k}", loc)
        if o is proto:
            o.location = loc
        f = k / max(1, n - 1) * (len(cols) - 1)
        o.color = bl.hex_rgba(cols[int(f)])
        balls.append(o)
    kit.frame(-W / 2 - 0.05, W / 2 + 0.05, 0.0, top + 0.55 + hw * math.tan(ang), lens=42, tilt=0.05)
    return {"track": balls[:120], "sound": "tick", "threshold": 0.6, "max_per_frame": 8, "events": []}
