"""1 cut vs N cuts: a solid cube sits on a pedestal. A taut wire slices it one
cut at a time (each cut opens a thin seam). Only when every cut is done does
the cube fall apart into its pieces under real rigid-body physics."""
NAME = "cuts"
FPS = 30

PALETTES = [
    {"bg": "#d9d9de", "colors": ["#ff5e78", "#ff9a5c", "#ffd25c", "#7ee08a", "#59c3ff", "#9b7bff"]},
    {"bg": "#1b1c22", "colors": ["#ff6fa3", "#ff9f4a", "#ffd85e", "#5ee6c9", "#4aa8ff", "#a77bff"]},
    {"bg": "#efe7dc", "colors": ["#e76f51", "#f4a261", "#e9c46a", "#8ab17d", "#2a9d8f", "#264653"]},
    {"bg": "#b8b8bb", "colors": ["#e8b04a"] * 6, "mat": "gold"},
    {"bg": "#c9c7c2", "colors": ["#ecebe7"] * 6, "mat": "marble"},
]


def sample_params(rng):
    sets = [[1, 2, 3, 4, 5], [1, 2, 3, 5, 7], [1, 2, 4, 6, 8], [1, 2, 3, 4, 6]]
    return {"cuts": [int(x) for x in sets[int(rng.integers(len(sets)))]],
            "palette": int(rng.integers(len(PALETTES))),
            "material": str(rng.choice(["plastic", "glossy", "ceramic", "rubber"])),
            "pedestal_r": float(rng.uniform(.2, .28)), "cam_side": float(rng.uniform(-1.0, 1.0))}


def timeline(c):
    """Cut schedule for c cuts per axis: list of (axis, plane_index, t0, dur), release time, total."""
    K = 3 * c
    d = min(0.45, max(0.12, 2.6 / K))
    t = 0.5
    cuts = []
    for axis in (0, 1, 2):
        for p in range(c):
            cuts.append((axis, p, t, d * 0.85))
            t += d
    release = t + 0.35
    return cuts, release, release + 3.4


def plan(P):
    shots = []
    for i, c in enumerate(P["cuts"]):
        _, _, total = timeline(c)
        pieces = (c + 1) ** 3
        shots.append({"frames": int(total * FPS), "label": f"{3 * c} cut{'s' if c > 1 else ''}",
                      "sub": f"{pieces:,} pieces", "cuts": c, "i": i})
    return shots


SOUND = {"plastic": "wood", "glossy": "wood", "ceramic": "glass", "rubber": "thud", "gold": "metal", "marble": "crack"}


def facts(P):
    return {"cuts": [3 * c for c in P["cuts"]], "max_pieces": (P["cuts"][-1] + 1) ** 3, "material": P["material"]}


def build(P, shot, quality):
    import bpy
    from simlab.three_d import bl

    pal = PALETTES[P["palette"]]
    mat_kind = pal.get("mat", P["material"])
    c = shot["cuts"]
    n = c + 1
    frames = shot["frames"]
    cuts, release, _ = timeline(c)
    bl.reset(frames=frames, samples=14, quality=quality)
    dark = pal["bg"] < "#5"
    bl.studio(pal["bg"], light="dramatic" if dark else "soft")
    bl.rb_world(frames, substeps=20 if n < 7 else 14, iterations=20)

    top_z = 0.9
    bpy.ops.mesh.primitive_cylinder_add(radius=P["pedestal_r"], depth=top_z, location=(0, 0, top_z / 2), vertices=64)
    ped = bpy.context.active_object
    bl.smooth(ped)
    bl.assign(ped, bl.textured("ped", "concrete") if "mat" in pal else bl.material("pedestal", pal["bg"], "plastic", rough=.45))
    bl.rb_add(ped, "PASSIVE", "CYLINDER", friction=.7)
    floor = bl.box("floor_col", (40, 40, 1), (0, 0, -0.5))
    floor.hide_render = True
    bl.rb_add(floor, "PASSIVE", "BOX", friction=.6)

    # one colour per stage, stepping linearly along the palette
    color = pal["colors"][shot["i"] % len(pal["colors"])]
    if mat_kind in ("gold", "marble"):
        mat = bl.textured("pieces", mat_kind)
    else:
        mat = bl.material("pieces", color, mat_kind)

    L = 1.0
    s = L / n
    gap = 0.006
    proto = bl.box("piece", (s - 0.0004, s - 0.0004, s - 0.0004), (0, 0, -10))
    bl.assign(proto, mat)
    bl.rb_add(proto, "ACTIVE", "BOX", mass=max(0.05, 600 * s ** 3), friction=.55,
              bounce=.12 if mat_kind != "rubber" else .4)
    base = {}
    objs = []
    for i in range(n):
        for j in range(n):
            for k in range(n):
                x = (i - (n - 1) / 2) * s
                y = (j - (n - 1) / 2) * s
                z = top_z + s / 2 + k * s
                o = proto if not objs else bl.rb_clone(proto, f"p{i}_{j}_{k}", (x, y, z))
                if o is proto:
                    o.location = (x, y, z)
                base[o.name] = (i, j, k, [x, y, z])
                objs.append(o)

    # kinematic hold: every cut opens a seam (pieces past the plane slide by `gap`)
    rf = int(release * FPS) + 1
    offset = {o.name: [0.0, 0.0, 0.0] for o in objs}
    for o in objs:
        o.rigid_body.kinematic = True
        o.keyframe_insert("location", frame=1)
    for (axis, p, t0, dur) in cuts:
        f_open = int((t0 + dur) * FPS) + 1
        for o in objs:
            idx = base[o.name][axis]
            if idx > p:
                o.location = [base[o.name][3][q] + offset[o.name][q] for q in range(3)]
                o.keyframe_insert("location", frame=f_open)
                offset[o.name][axis] += gap
                o.location = [base[o.name][3][q] + offset[o.name][q] for q in range(3)]
                o.keyframe_insert("location", frame=f_open + 2)
    for o in objs:
        o.rigid_body.keyframe_insert("kinematic", frame=1)
        o.rigid_body.keyframe_insert("kinematic", frame=rf - 1)
        o.rigid_body.kinematic = False
        o.rigid_body.keyframe_insert("kinematic", frame=rf)

    # the wire: a taut thin string that sweeps through each cut plane
    bpy.ops.mesh.primitive_cylinder_add(radius=0.004, depth=1.9, vertices=12, location=(0, 0, 30))
    wire = bpy.context.active_object
    bl.assign(wire, bl.material("wire", "#202024" if not dark else "#e8e8ec", "metal", rough=.25))
    span = L / 2 + 0.2
    park = (0, 0, 30)

    def key(frame, loc, rot):
        wire.location = loc
        wire.rotation_euler = rot
        wire.keyframe_insert("location", frame=frame)
        wire.keyframe_insert("rotation_euler", frame=frame)

    key(1, park, (0, 0, 0))
    events = []
    zc = top_z + L / 2
    for (axis, p, t0, dur) in cuts:
        pos = (p + 1 - n / 2) * s          # plane coordinate between piece p and p+1
        f0, f1 = int(t0 * FPS) + 1, int((t0 + dur) * FPS) + 1
        if axis == 0:     # vertical plane x = pos, wire along y, sweeps down
            rot, a, b = (1.5708, 0, 0), (pos, 0, zc + span), (pos, 0, zc - span)
        elif axis == 1:   # vertical plane y = pos, wire along x, sweeps down
            rot, a, b = (0, 1.5708, 0), (0, pos, zc + span), (0, pos, zc - span)
        else:             # horizontal plane z = top + pos, wire along y, sweeps across
            rot, a, b = (1.5708, 0, 0), (-span, 0, zc + pos), (span, 0, zc + pos)
        key(f0 - 1, park, rot)
        key(f0, a, rot)
        key(f1, b, rot)
        key(f1 + 1, park, rot)
        events.append({"t": round(t0, 3), "kind": "slice", "intensity": .4, "gain": .6})
    for o in [wire] + objs:
        ad = o.animation_data
        if ad and ad.action:
            for fc in getattr(ad.action, "fcurves", []):
                for kp in fc.keyframe_points:
                    kp.interpolation = "LINEAR"

    bl.camera((P["cam_side"], -4.4, 2.3), (0, 0, 1.0), lens=50)
    return {"track": objs, "sound": SOUND.get(mat_kind, "wood"), "events": events, "threshold": 1.0, "max_per_frame": 4}
