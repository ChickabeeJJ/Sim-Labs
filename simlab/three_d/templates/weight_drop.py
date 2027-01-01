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

# Calibrated masses & restitution for the real GENERIC_SPRING steel coil (Stages 0-2 rebound high; 3-4 snap/obliterate)
SPRING_MASS = [2.4, 4.0, 6.4, 38.0, 125.0]
SPRING_BOUNCE = [0.30, 0.35, 0.42, 0.08, 0.05]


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
        "spring_pad": "STEEL SPRING",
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
        if P["structure"] == "spring_pad":
            verdicts = {
                0: ("LAUNCHED!", (52, 211, 153)),
                1: ("BOUNCED BACK!", (56, 189, 248)),
                2: ("REBOUNDED!", (245, 166, 35)),
                3: ("SPRING SNAPPED", (244, 96, 54)),
                4: ("OBLITERATED", (244, 63, 62)),
            }
        else:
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


def _add_spring_joint(obj1, obj2, stiffness: float, damping: float, z_min: float, z_max: float,
                      break_th: float | None = None, disable_collisions: bool = True):
    """Attach a real Bullet GENERIC_SPRING (SPRING2) constraint allowing vertical spring compression & rebound."""
    import bpy
    emp = bpy.data.objects.new(f"sp_{obj1.name}_{obj2.name}", None)
    emp.location = tuple(obj2.location)
    bpy.context.scene.collection.objects.link(emp)
    bpy.ops.object.select_all(action="DESELECT")
    emp.select_set(True)
    bpy.context.view_layer.objects.active = emp
    bpy.ops.rigidbody.constraint_add(type="GENERIC_SPRING")
    c = emp.rigid_body_constraint
    c.object1 = obj1
    c.object2 = obj2
    c.disable_collisions = disable_collisions
    c.spring_type = "SPRING2"
    c.use_limit_lin_x = True; c.limit_lin_x_lower = 0.0; c.limit_lin_x_upper = 0.0
    c.use_limit_lin_y = True; c.limit_lin_y_lower = 0.0; c.limit_lin_y_upper = 0.0
    c.use_limit_lin_z = True; c.limit_lin_z_lower = float(z_min); c.limit_lin_z_upper = float(z_max)
    c.use_limit_ang_x = True; c.limit_ang_x_lower = 0.0; c.limit_ang_x_upper = 0.0
    c.use_limit_ang_y = True; c.limit_ang_y_lower = 0.0; c.limit_ang_y_upper = 0.0
    c.use_limit_ang_z = True; c.limit_ang_z_lower = 0.0; c.limit_ang_z_upper = 0.0
    c.use_spring_z = True
    c.spring_stiffness_z = float(stiffness)
    c.spring_damping_z = float(damping)
    if break_th is not None:
        c.use_breaking = True
        c.breaking_threshold = float(break_th)
    return emp


def _helix_tube_verts(r_coil: float, r_wire: float, turns: float, height: float,
                      n_seg: int = 160, n_ring: int = 14, a0: float = 0.0, a1: float | None = None,
                      flat_ends: bool = True):
    """Compute closed tubular 3D helical spring vertices (origin at z=0, top at z=height)."""
    from mathutils import Vector
    if a1 is None:
        a1 = turns * 2.0 * math.pi

    def _center(u: float) -> Vector:
        u = max(0.0, min(1.0, u))
        th = a0 + (a1 - a0) * u
        if flat_ends:
            u_end = 0.055
            if u <= u_end:
                s = 0.0
            elif u >= 1.0 - u_end:
                s = 1.0
            else:
                t = (u - u_end) / (1.0 - 2.0 * u_end)
                # Gentle ease into active coils so ends sit flush without kinks
                s = t
        else:
            s = u
        z = r_wire + max(0.01, height - 2.0 * r_wire) * s
        return Vector((r_coil * math.cos(th), r_coil * math.sin(th), z))

    pts = [_center(i / n_seg) for i in range(n_seg + 1)]
    verts = []
    for i in range(n_seg + 1):
        u = i / n_seg
        th = a0 + (a1 - a0) * u
        p = pts[i]
        p_prev = pts[max(0, i - 1)]
        p_next = pts[min(n_seg, i + 1)]
        t_vec = (p_next - p_prev)
        if t_vec.length < 1e-8:
            t_vec = Vector((-math.sin(th), math.cos(th), 0.0))
        else:
            t_vec.normalize()
        r_vec = Vector((math.cos(th), math.sin(th), 0.0))
        n_vec = r_vec - r_vec.dot(t_vec) * t_vec
        if n_vec.length < 1e-6:
            n_vec = Vector((1.0, 0.0, 0.0))
        else:
            n_vec.normalize()
        b_vec = t_vec.cross(n_vec).normalized()
        for j in range(n_ring):
            phi = 2.0 * math.pi * j / n_ring
            v = p + r_wire * (math.cos(phi) * n_vec + math.sin(phi) * b_vec)
            verts.append((v.x, v.y, v.z))
    return verts


def _helix_faces(n_seg: int, n_ring: int):
    faces = []
    for i in range(n_seg):
        r0 = i * n_ring
        r1 = (i + 1) * n_ring
        for j in range(n_ring):
            jn = (j + 1) % n_ring
            faces.append((r0 + j, r0 + jn, r1 + jn, r1 + j))
    # End caps (outward normals)
    faces.append(tuple(range(n_ring)))
    last = n_seg * n_ring
    faces.append(tuple(last + (n_ring - 1 - j) for j in range(n_ring)))
    return faces


def _build_helix_spring(name: str, r_coil: float, r_wire: float, turns: float,
                        rest_h: float, min_h: float, base_z: float, mat, bl):
    """Build a smooth 3D steel helical coil spring with a wire-preserving Squash shape key."""
    import bpy
    n_seg, n_ring = 160, 14
    v_rest = _helix_tube_verts(r_coil, r_wire, turns, rest_h, n_seg, n_ring, flat_ends=True)
    v_comp = _helix_tube_verts(r_coil, r_wire, turns, min_h, n_seg, n_ring, flat_ends=True)
    faces = _helix_faces(n_seg, n_ring)
    me = bpy.data.meshes.new(name)
    me.from_pydata(v_rest, [], faces)
    me.update()
    obj = bpy.data.objects.new(name, me)
    obj.location = (0.0, 0.0, base_z)
    bpy.context.scene.collection.objects.link(obj)
    bl.smooth(obj)
    bl.assign(obj, mat)
    obj.shape_key_add(name="Basis", from_mix=False)
    sk = obj.shape_key_add(name="Squash", from_mix=False)
    sk.slider_min = -0.65
    sk.slider_max = 1.35
    for idx, co in enumerate(v_comp):
        sk.data[idx].co = co
    sk.value = 0.0
    return obj, sk


def _build_coil_arc(name: str, r_coil: float, r_wire: float, a0: float, a1: float,
                    arc_h: float, loc_z: float, mat, bl):
    """Build a curved steel coil-arc debris segment for broken spring overload stages."""
    import bpy
    n_seg, n_ring = 28, 10
    verts = _helix_tube_verts(r_coil, r_wire, 1.0, arc_h, n_seg, n_ring, a0=a0, a1=a1, flat_ends=False)
    # Recenter around geometry centroid so Bullet rigid body center of mass is accurate
    cx = sum(v[0] for v in verts) / len(verts)
    cy = sum(v[1] for v in verts) / len(verts)
    cz = sum(v[2] for v in verts) / len(verts)
    cverts = [(v[0] - cx, v[1] - cy, v[2] - cz) for v in verts]
    faces = _helix_faces(n_seg, n_ring)
    me = bpy.data.meshes.new(name)
    me.from_pydata(cverts, [], faces)
    me.update()
    obj = bpy.data.objects.new(name, me)
    obj.location = (cx, cy, loc_z + cz)
    bpy.context.scene.collection.objects.link(obj)
    bl.smooth(obj)
    bl.assign(obj, mat)
    return obj


def _build_cap_sector(name: str, r_out: float, h: float, a0: float, a1: float,
                      loc_z: float, mat, trim_mat, bl, steps: int = 14):
    """Build a 90-degree circular pie-wedge sector of the steel top cap with matching outer red rim."""
    import bpy
    verts = []
    # Slight radial inset from origin so 4 wedges never overlap at the center
    r_in = 0.014
    zh = h * 0.5
    for k in range(steps + 1):
        a = a0 + (a1 - a0) * (k / steps)
        ca, sa = math.cos(a), math.sin(a)
        verts.append((r_in * ca, r_in * sa, -zh))   # 0: inner bottom
        verts.append((r_out * ca, r_out * sa, -zh)) # 1: outer bottom
        verts.append((r_out * ca, r_out * sa, +zh)) # 2: outer top
        verts.append((r_in * ca, r_in * sa, +zh))   # 3: inner top

    cx = sum(v[0] for v in verts) / len(verts)
    cy = sum(v[1] for v in verts) / len(verts)
    cverts = [(v[0] - cx, v[1] - cy, v[2]) for v in verts]

    faces = []
    for k in range(steps):
        b0 = k * 4
        b1 = (k + 1) * 4
        faces.append((b0 + 0, b1 + 0, b1 + 1, b0 + 1)) # bottom (-Z)
        faces.append((b0 + 1, b1 + 1, b1 + 2, b0 + 2)) # outer rim
        faces.append((b0 + 2, b1 + 2, b1 + 3, b0 + 3)) # top (+Z)
        faces.append((b0 + 3, b1 + 3, b1 + 0, b0 + 0)) # inner arc
    # Radial side caps
    faces.append((0, 1, 2, 3))
    e = steps * 4
    faces.append((e + 3, e + 2, e + 1, e + 0))

    me = bpy.data.meshes.new(name)
    me.from_pydata(cverts, [], faces)
    me.update()
    obj = bpy.data.objects.new(name, me)
    obj.location = (cx, cy, loc_z)
    bpy.context.scene.collection.objects.link(obj)
    obj.data.materials.append(mat)
    obj.data.materials.append(trim_mat)
    # Assign red safety trim material to the outer curved rim faces (index 1 of every step's 4 faces)
    for k in range(steps):
        obj.data.polygons[k * 4 + 1].material_index = 1
    bv = obj.modifiers.new("bev", "BEVEL"); bv.width = 0.008; bv.segments = 2
    bl.smooth(obj)
    return obj


def _build_dropper(P, stage, r, start_z, bl, mass_override=None, bounce_override=None):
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

    mass = mass_override if mass_override is not None else STAGE_MASS[min(stage, len(STAGE_MASS) - 1)]
    bounce = bounce_override if bounce_override is not None else STAGE_BOUNCE[min(stage, len(STAGE_BOUNCE) - 1)]
    damp = (0.005, 0.03) if mass_override is not None else (0.02, 0.04)
    bl.rb_add(o, "ACTIVE", cshape, mass=mass, friction=0.38, bounce=bounce, margin=0.002, damping=damp)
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
    post_bake_fn = None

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

    else:  # spring_pad -> real industrial helical steel coil spring with Bullet GENERIC_SPRING rebound
        sound_kind = "metal"
        steel_m = bl.textured("sp_steel", "brushed", color="#9fa6b2")
        dark_steel_m = bl.textured("sp_dark_steel", "brushed", color="#333944")
        chrome_m = bl.textured("sp_chrome", "chrome")
        trim_m = bl.material("sp_trim", "#ef4444", "plastic")

        top_z = 0.90
        base_top = 0.12
        plate_h = 0.09
        plate_z = top_z - plate_h / 2.0
        rest_h = (plate_z - plate_h / 2.0) - base_top  # 0.69 m uncompressed coil gap
        min_h = 0.16                                   # coil-bound compressed height

        # Heavy circular machined base flange + recessed spring seat + central guide pin
        bpy.ops.mesh.primitive_cylinder_add(radius=0.58, depth=0.10, vertices=48, location=(0, 0, 0.05))
        base = bpy.context.active_object
        base.name = "sp_base"
        bv = base.modifiers.new("bev", "BEVEL"); bv.width = 0.012; bv.segments = 3
        bl.smooth(base)
        bl.assign(base, dark_steel_m)
        bl.rb_add(base, "PASSIVE", "CYLINDER", friction=0.65, bounce=0.20)

        bpy.ops.mesh.primitive_cylinder_add(radius=0.39, depth=0.036, vertices=40, location=(0, 0, 0.112))
        collar = bpy.context.active_object
        collar.name = "sp_collar"
        bl.smooth(collar)
        bl.assign(collar, steel_m)

        bpy.ops.mesh.primitive_cylinder_add(radius=0.075, depth=0.20, vertices=28, location=(0, 0, 0.20))
        guide = bpy.context.active_object
        guide.name = "sp_guide"
        bl.smooth(guide)
        bl.assign(guide, dark_steel_m)

        # Anchor bolts around the base perimeter
        for b_i in range(6):
            ang = b_i * math.pi / 3.0
            bpy.ops.mesh.primitive_cylinder_add(
                radius=0.036, depth=0.032, vertices=6,
                location=(0.48 * math.cos(ang), 0.48 * math.sin(ang), 0.108),
            )
            bolt = bpy.context.active_object
            bolt.name = f"sp_bolt_{b_i}"
            bl.assign(bolt, chrome_m)

        # Real continuous 3D helical steel coil spring with wire-preserving Squash shape key
        spring_helix, squash_sk = _build_helix_spring(
            "spring_helix", r_coil=0.30, r_wire=0.048, turns=5.2,
            rest_h=rest_h, min_h=min_h, base_z=base_top, mat=chrome_m, bl=bl,
        )

        if stage <= 2:
            # Elastic rebound stages: solid machined circular steel top cap on real Bullet GENERIC_SPRING
            bpy.ops.mesh.primitive_cylinder_add(radius=0.48, depth=plate_h, vertices=48, location=(0, 0, plate_z))
            spring_plate = bpy.context.active_object
            spring_plate.name = "spring_plate"
            bv = spring_plate.modifiers.new("bev", "BEVEL"); bv.width = 0.014; bv.segments = 3
            bl.smooth(spring_plate)
            bl.assign(spring_plate, steel_m)
            plate_bounce = [0.28, 0.42, 0.52][stage]
            bl.rb_add(spring_plate, "ACTIVE", "CYLINDER", mass=1.15, friction=0.35,
                      bounce=plate_bounce, margin=0.002, damping=(0.004, 0.04))
            debris.append(spring_plate)

            # High-contrast industrial rim collar locked to spring_plate so motion reads crisply
            bpy.ops.mesh.primitive_torus_add(
                major_radius=0.476, minor_radius=0.014, major_segments=48, minor_segments=12,
                location=(0, 0, 0),
            )
            trim = bpy.context.active_object
            trim.name = "sp_trim"
            bl.smooth(trim)
            bl.assign(trim, trim_m)
            trim.parent = spring_plate

            _add_spring_joint(
                base, spring_plate, stiffness=480.0, damping=0.025,
                z_min=-0.56, z_max=0.32, break_th=None, disable_collisions=True,
            )

            def _spring_post_bake(records, f0, _plate=spring_plate, _sk=squash_sk,
                                  _ph=plate_h, _bt=base_top, _rh=rest_h, _mh=min_h):
                recs = records.get(_plate, [])
                min_z, max_z, max_sq = 99.0, -99.0, 0.0
                for idx, (loc, _rot) in enumerate(recs):
                    pz = loc[2]
                    gap = max(0.13, (pz - _ph * 0.5) - _bt)
                    val = (_rh - gap) / max(0.05, _rh - _mh)
                    val = max(-0.55, min(1.18, val))
                    _sk.value = val
                    _sk.keyframe_insert("value", frame=f0 + idx)
                    min_z = min(min_z, pz)
                    max_z = max(max_z, pz)
                    max_sq = max(max_sq, val)
                return {"min_plate_z": round(min_z, 3), "max_plate_z": round(max_z, 3), "max_squash": round(max_sq, 3)}

            post_bake_fn = _spring_post_bake
        else:
            # Overload stages (10 Tons / 100 Tons / NEUTRON STAR): looks identical at frame 1,
            # compresses briefly on impact, then SNAPS & blasts the 4 circular cap wedges + coil arcs apart!
            caps = []
            gap_ang = 0.025
            for q_i in range(4):
                a0 = q_i * (math.pi * 0.5) + gap_ang
                a1 = (q_i + 1) * (math.pi * 0.5) - gap_ang
                cap = _build_cap_sector(
                    f"sp_cap_{q_i}", r_out=0.48, h=plate_h,
                    a0=a0, a1=a1, loc_z=plate_z,
                    mat=steel_m, trim_mat=trim_m, bl=bl,
                )
                bl.rb_add(cap, "ACTIVE", "CONVEX_HULL", mass=0.30, friction=0.42,
                          bounce=0.06, margin=0.002, damping=(0.02, 0.04))
                caps.append(cap)
                debris.append(cap)

            # Constrain all 4 circular cap wedges to the base with breakable GENERIC_SPRING joints
            # (calibrated so they hold steady before impact, compress briefly, then violently snap!)
            sp_brk = 0.85 if stage == 3 else 0.65
            cap_brk = 0.30 if stage == 3 else 0.22
            for q_i, cap in enumerate(caps):
                _add_spring_joint(
                    base, cap, stiffness=120.0, damping=0.06,
                    z_min=-0.56, z_max=0.20,
                    break_th=sp_brk,
                    disable_collisions=False,
                )
                _add_fixed_joint(cap, caps[(q_i + 1) % 4], break_th=cap_brk)
            spring_hub = caps[0]

            # 4 non-overlapping curved steel coil arcs staged below the snap height (revealed on snap!)
            coil_frags = []
            for k in range(4):
                a0 = k * 2.35 + rng.uniform(-0.18, 0.18)
                arc = _build_coil_arc(
                    f"coil_frag_{k}", r_coil=0.30, r_wire=0.042,
                    a0=a0, a1=a0 + 4.1, arc_h=0.088,
                    loc_z=base_top + 0.018 + k * 0.104, mat=chrome_m, bl=bl,
                )
                bl.rb_add(arc, "ACTIVE", "CONVEX_HULL", mass=0.85, friction=0.42, bounce=0.25, margin=0.002)
                _add_fixed_joint(base, arc, break_th=1.1 if stage == 3 else 0.75)
                coil_frags.append(arc)
                debris.append(arc)

            def _spring_snap_post_bake(records, f0, _caps=caps, _hx=spring_helix, _sk=squash_sk,
                                       _frags=coil_frags, _ph=plate_h, _bt=base_top, _rh=rest_h, _mh=min_h):
                n_rec = min(len(records.get(c, [])) for c in _caps)
                snap_idx = None
                for idx in range(n_rec):
                    zs = [records[c][idx][0][2] for c in _caps]
                    avg_z = sum(zs) / len(zs)
                    spread = max(zs) - min(zs)
                    if idx >= 17 and (avg_z < 0.62 or spread > 0.06):
                        snap_idx = idx
                        break
                if snap_idx is None:
                    snap_idx = min(n_rec - 1, 21)
                snap_f = f0 + snap_idx

                # Animate intact helical spring compressing cleanly up to snap frame
                for idx in range(min(n_rec, snap_idx + 1)):
                    avg_z = sum(records[c][idx][0][2] for c in _caps) / len(_caps)
                    gap = max(0.14, (avg_z - _ph * 0.5) - _bt)
                    val = max(-0.15, min(1.12, (_rh - gap) / max(0.05, _rh - _mh)))
                    _sk.value = val
                    _sk.keyframe_insert("value", frame=f0 + idx)

                # Visibility swap at exact overload snap frame
                _hx.hide_render = False; _hx.hide_viewport = False
                _hx.keyframe_insert("hide_render", frame=f0)
                _hx.keyframe_insert("hide_viewport", frame=f0)
                if snap_f > f0:
                    _hx.keyframe_insert("hide_render", frame=snap_f - 1)
                    _hx.keyframe_insert("hide_viewport", frame=snap_f - 1)
                _hx.hide_render = True; _hx.hide_viewport = True
                _hx.keyframe_insert("hide_render", frame=snap_f)
                _hx.keyframe_insert("hide_viewport", frame=snap_f)

                for fr in _frags:
                    fr.hide_render = True; fr.hide_viewport = True
                    fr.keyframe_insert("hide_render", frame=f0)
                    fr.keyframe_insert("hide_viewport", frame=f0)
                    if snap_f > f0:
                        fr.keyframe_insert("hide_render", frame=snap_f - 1)
                        fr.keyframe_insert("hide_viewport", frame=snap_f - 1)
                    fr.hide_render = False; fr.hide_viewport = False
                    fr.keyframe_insert("hide_render", frame=snap_f)
                    fr.keyframe_insert("hide_viewport", frame=snap_f)
                return {"snap_frame": snap_f}

            post_bake_fn = _spring_snap_post_bake

    # Create the real physics dropped weight above the structure
    start_z = top_z + r + drop_h
    if struct == "spring_pad":
        weight = _build_dropper(
            P, stage, r, start_z, bl,
            mass_override=SPRING_MASS[min(stage, len(SPRING_MASS) - 1)],
            bounce_override=SPRING_BOUNCE[min(stage, len(SPRING_BOUNCE) - 1)],
        )
    else:
        weight = _build_dropper(P, stage, r, start_z, bl)

    # Slight horizontal micro-offset/spin on release so collapses look 100% organic and never sterile
    if stage >= 2:
        jitter = 0.006 if (struct == "spring_pad" and stage == 2) else 0.025
        weight.location.x = rng.uniform(-jitter, jitter)
        weight.location.y = rng.uniform(-jitter * 0.8, jitter * 0.8)

    # Frame camera cleanly showing drop path, spring bounce arc (below top HUD!), and floor debris landing zone
    if struct == "spring_pad":
        bl.camera((P["cam_side"] * 2.0, -4.35, 1.56), (0.0, 0.0, 0.90), lens=40)
    else:
        bl.camera((P["cam_side"] * 2.0, -3.95, 1.38), (0.0, 0.0, 0.72), lens=40)

    # Exact physics fall time to first contact: t = sqrt(2 * drop_h / g)
    t_hit = math.sqrt(2.0 * drop_h / 9.81)  # ~0.562 s

    # Cinema-grade layered sound design synced to physics impact + real bl.Tracker debris impacts!
    ev = [
        {"t": max(0.05, t_hit - 0.36), "kind": "heavy_whoosh", "intensity": 0.35 + 0.65 * frac},
    ]
    if struct == "spring_pad":
        if stage == 0:
            ev += [
                {"t": t_hit, "kind": "metal_clang", "intensity": 0.42, "pitch": 420},
                {"t": t_hit + 0.02, "kind": "spring_boing", "intensity": 0.85, "pitch": 175},
                {"t": t_hit + 0.82, "kind": "spring_boing", "intensity": 0.48, "pitch": 195},
            ]
        elif stage == 1:
            ev += [
                {"t": t_hit, "kind": "thud", "intensity": 0.68, "pitch": 82},
                {"t": t_hit + 0.03, "kind": "spring_boing", "intensity": 0.96, "pitch": 135},
                {"t": t_hit + 1.15, "kind": "spring_boing", "intensity": 0.68, "pitch": 148},
            ]
        elif stage == 2:
            ev += [
                {"t": t_hit, "kind": "sub_boom", "intensity": 0.62, "pitch": 58},
                {"t": t_hit + 0.04, "kind": "spring_boing", "intensity": 1.0, "pitch": 108},
                {"t": t_hit + 1.05, "kind": "spring_boing", "intensity": 0.55, "pitch": 122},
            ]
        elif stage == 3:
            ev += [
                {"t": t_hit, "kind": "spring_boing", "intensity": 0.72, "pitch": 96},
                {"t": t_hit + 0.06, "kind": "sub_boom", "intensity": 0.92, "pitch": 46},
                {"t": t_hit + 0.07, "kind": "crack", "intensity": 0.95},
                {"t": t_hit + 0.08, "kind": "metal_clang", "intensity": 1.0, "pitch": 260},
            ]
        else:  # Finale (100 Tons / NEUTRON STAR)
            ev += [
                {"t": t_hit, "kind": "sub_boom", "intensity": 1.0, "pitch": 36},
                {"t": t_hit + 0.01, "kind": "metal_clang", "intensity": 1.0, "pitch": 210},
                {"t": t_hit + 0.03, "kind": "boom", "intensity": 1.0},
                {"t": t_hit + 0.40, "kind": "sub_boom", "intensity": 0.92, "pitch": 34},
                {"t": t_hit + 0.44, "kind": "metal_clang", "intensity": 0.85, "pitch": 180},
            ]
    elif stage == 0:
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

    res = {
        "track": [weight] + debris[:48],
        "sound": sound_kind,
        "threshold": 1.0,
        "max_per_frame": 8,
        "impact_gain": 0.55,
        "events": ev,
    }
    if post_bake_fn is not None:
        res["post_bake"] = post_bake_fn
    return res
