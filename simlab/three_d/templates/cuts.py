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
    # 0 = a single cut (one wire, one round); n>0 = n wires on each of the 3 sides
    # last stage ~10,000 pieces (21 cuts per side -> 22^3 = 10,648)
    sets = [[0, 1, 3, 7, 13, 21], [0, 1, 2, 5, 11, 21], [0, 1, 4, 9, 21], [0, 2, 6, 12, 21]]
    return {"cuts": [int(x) for x in sets[int(rng.integers(len(sets)))]],
            "palette": int(rng.integers(len(PALETTES))),
            "material": str(rng.choice(["plastic", "glossy", "ceramic", "rubber"])),
            "pedestal_r": float(rng.uniform(.2, .28)), "cam_side": float(rng.uniform(-1.0, 1.0)),
            "block": str(rng.choice(["cube", "cube", "tall", "slab"])),
            "target": str(rng.choice(["pedestal", "pedestal", "spike", "wedge", "floor"]))}


def grid(c):
    """pieces per axis (x, y, z) for a stage."""
    return (2, 1, 1) if c == 0 else (c + 1, c + 1, c + 1)


def total_cuts(c):
    return 1 if c == 0 else 3 * c


def timeline(c):
    """At most 3 rounds: every wire on one side sweeps through at once.
    Returns [(axis, t0, dur)], release time (cube unanchors and drops), total."""
    rounds = [0] if c == 0 else [0, 1, 2]
    d = 0.3
    t = 0.3
    cuts = []
    for axis in rounds:
        cuts.append((axis, t, d))
        t += d + 0.08
    release = t + 0.15
    return cuts, release, release + 2.6


def plan(P):
    shots = []
    for i, c in enumerate(P["cuts"]):
        _, _, total = timeline(c)
        gx, gy, gz = grid(c)
        pieces = gx * gy * gz
        k = total_cuts(c)
        shots.append({"frames": int(total * FPS), "label": f"{k} cut{'s' if k > 1 else ''}",
                      "sub": f"{pieces:,} pieces", "cuts": c, "i": i})
    return shots


SOUND = {"plastic": "wood", "glossy": "wood", "ceramic": "glass", "rubber": "thud", "gold": "metal", "marble": "crack"}


def facts(P):
    return {"cuts": [total_cuts(c) for c in P["cuts"]], "max_pieces": (P["cuts"][-1] + 1) ** 3, "material": P["material"]}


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
    bl.rb_world(frames, substeps=20 if n < 7 else (12 if n < 15 else 8), iterations=16 if n < 15 else 10)

    floor = bl.box("floor_col", (40, 40, 1), (0, 0, -0.5))
    floor.hide_render = True
    bl.rb_add(floor, "PASSIVE", "BOX", friction=.6)
    # what the cut block drops onto: overhanging pieces tumble off / split around it
    tgt = P.get("target", "pedestal")
    ped_top = 0.55 if tgt != "floor" else 0.0
    ped = None
    if tgt == "pedestal":
        bpy.ops.mesh.primitive_cylinder_add(radius=P["pedestal_r"], depth=ped_top, location=(0, 0, ped_top / 2), vertices=64)
        ped = bpy.context.active_object
        shape = "CYLINDER"
    elif tgt == "spike":
        bpy.ops.mesh.primitive_cone_add(radius1=0.3, radius2=0.01, depth=ped_top, location=(0, 0, ped_top / 2), vertices=48)
        ped = bpy.context.active_object
        shape = "MESH"
    elif tgt == "wedge":
        bpy.ops.mesh.primitive_cylinder_add(radius=0.32, depth=1.6, vertices=3, location=(0, 0, 0))
        ped = bpy.context.active_object
        ped.rotation_euler = (0, 1.5708, 0)
        ped.rotation_euler.rotate_axis("Z", 1.5708)
        bpy.ops.object.transform_apply(rotation=True)
        ped.location.z = ped_top - 0.32
        shape = "MESH"
    if ped is not None:
        bl.smooth(ped)
        bl.assign(ped, bl.textured("ped", "concrete") if "mat" in pal else bl.material("pedestal", pal["bg"], "plastic", rough=.45))
        bl.rb_add(ped, "PASSIVE", shape, friction=.7)

    # one colour per stage, stepping linearly along the palette
    color = pal["colors"][shot["i"] % len(pal["colors"])]
    if mat_kind in ("gold", "marble"):
        mat = bl.textured("pieces", mat_kind)
    else:
        mat = bl.material("pieces", color, mat_kind)

    Lx, Ly, Lz = {"cube": (1.0, 1.0, 1.0), "tall": (0.7, 0.7, 1.3), "slab": (1.3, 1.3, 0.5)}[P.get("block", "cube")]
    L = max(Lx, Ly, Lz)
    nx, ny, nz = grid(c)
    sx, sy, sz = Lx / nx, Ly / ny, Lz / nz
    gap = 0.006
    hang_z = ped_top + Lz / 2 + 0.35   # block hangs here while it is cut, then drops ~0.35 m
    proto = bl.box("piece", (sx - 0.0004, sy - 0.0004, sz - 0.0004), (0, 0, -10))
    bl.assign(proto, mat)
    bl.rb_add(proto, "ACTIVE", "BOX", mass=max(0.05, 600 * sx * sy * sz), friction=.55,
              bounce=.15 if mat_kind != "rubber" else .45)
    base = {}
    objs = []
    for i in range(nx):
        for j in range(ny):
            for k in range(nz):
                x = (i - (nx - 1) / 2) * sx
                y = (j - (ny - 1) / 2) * sy
                z = hang_z + (k - (nz - 1) / 2) * sz
                o = proto if not objs else bl.rb_clone(proto, f"p{i}_{j}_{k}", (x, y, z))
                if o is proto:
                    o.location = (x, y, z)
                base[o.name] = ((i, j, k), [x, y, z])
                objs.append(o)

    # kinematic hold: each round opens every seam on that side at once
    rf = int(release * FPS) + 1
    n_axis = (nx, ny, nz)
    for o in objs:
        o.rigid_body.kinematic = True
        o.keyframe_insert("location", frame=1)
    offset = {o.name: [0.0, 0.0, 0.0] for o in objs}
    for (axis, t0, dur) in cuts:
        f_open = int((t0 + dur) * FPS) + 1
        for o in objs:
            idx = base[o.name][0][axis]
            p0 = base[o.name][1]
            o.location = [p0[q] + offset[o.name][q] for q in range(3)]
            o.keyframe_insert("location", frame=f_open)
            offset[o.name][axis] += (idx - (n_axis[axis] - 1) / 2) * gap
            o.location = [p0[q] + offset[o.name][q] for q in range(3)]
            o.keyframe_insert("location", frame=f_open + 2)
    for o in objs:
        o.rigid_body.keyframe_insert("kinematic", frame=1)
        o.rigid_body.keyframe_insert("kinematic", frame=rf - 1)
        o.rigid_body.kinematic = False
        o.rigid_body.keyframe_insert("kinematic", frame=rf)

    # wires: one taut string per cut plane on the current side, all sweeping together
    wmat = bl.material("wire", "#202024" if not dark else "#e8e8ec", "metal", rough=.25)
    n_w = max(1, n_axis[0] - 1)
    wires = []
    for w in range(n_w):
        bpy.ops.mesh.primitive_cylinder_add(radius=0.004, depth=1.9, vertices=12, location=(0, 0, 30))
        wires.append(bpy.context.active_object)
        bl.assign(wires[-1], wmat)
    span = L / 2 + 0.3
    park = (0, 0, 30)

    def key(wire, frame, loc, rot):
        wire.location = loc
        wire.rotation_euler = rot
        wire.keyframe_insert("location", frame=frame)
        wire.keyframe_insert("rotation_euler", frame=frame)

    for wire in wires:
        key(wire, 1, park, (0, 0, 0))
    events = []
    for (axis, t0, dur) in cuts:
        f0, f1 = int(t0 * FPS) + 1, int((t0 + dur) * FPS) + 1
        n_planes = n_axis[axis] - 1
        size = (Lx, Ly, Lz)[axis] / n_axis[axis]
        for w, wire in enumerate(wires):
            if w >= n_planes:
                continue
            pos = (w + 1 - n_axis[axis] / 2) * size
            if axis == 0:
                rot, a, b = (1.5708, 0, 0), (pos, 0, hang_z + span), (pos, 0, hang_z - span)
            elif axis == 1:
                rot, a, b = (0, 1.5708, 0), (0, pos, hang_z + span), (0, pos, hang_z - span)
            else:
                rot, a, b = (1.5708, 0, 0), (-span, 0, hang_z + pos), (span, 0, hang_z + pos)
            key(wire, f0 - 1, park, rot)
            key(wire, f0, a, rot)
            key(wire, f1, b, rot)
            key(wire, f1 + 1, park, rot)
        events.append({"t": round(t0, 3), "kind": "slice", "intensity": .55, "gain": .7})
    events.append({"t": round(release, 3), "kind": "whoosh", "intensity": .3, "gain": .5})
    for o in wires + objs:
        ad = o.animation_data
        if ad and ad.action:
            for fc in getattr(ad.action, "fcurves", []):
                for kp in fc.keyframe_points:
                    kp.interpolation = "LINEAR"

    bl.camera((P["cam_side"], -4.8, hang_z + 0.45), (0, 0, hang_z - 0.45), lens=48)
    return {"track": objs, "sound": SOUND.get(mat_kind, "wood"), "events": events, "threshold": 1.0, "max_per_frame": 4}
