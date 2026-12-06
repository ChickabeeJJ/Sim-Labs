"""1 g vs 100 kg: balls of increasing mass dropped on the same stretched sheet."""
NAME = "trampoline"
STAGE_FRAMES = 96
MASSES = [("1 g", 0.001), ("100 g", 0.1), ("1 kg", 1), ("10 kg", 10), ("50 kg", 50), ("100 kg", 100), ("1 t", 1000)]


def sample_params(rng):
    from simlab.three_d import kit
    start = int(rng.integers(0, 2))
    picks = MASSES[start:start + int(rng.integers(5, 7))]
    return {"masses": [list(m) for m in picks], "pal": kit.pal_param(rng), "ball": str(rng.choice(["chrome", "gold", "glossy"])),
            "layers": int(rng.integers(1, 4))}


def plan(P):
    return [{"frames": STAGE_FRAMES, "label": m[0], "sub": "", "mass": m[1], "i": i} for i, m in enumerate(P["masses"])]


def facts(P):
    return {"stages": [s["label"] for s in plan(P)], "topic": "mass"}


def build(P, shot, quality):
    import math
    import bpy
    from simlab.three_d import bl, kit
    pal = kit.setup(P, shot, quality)
    frames = shot["frames"]
    kit.floor_col(collision=True)
    frame_m = bl.material("fr", "#2b2b30", "metal", rough=.35)
    for x in (-0.75, 0.75):
        for y in (-0.75, 0.75):
            p = bl.box("leg", (0.06, 0.06, 0.9), (x, y, 0.45))
            bl.assign(p, frame_m)
    sheets = []
    for L in range(P["layers"]):
        z = 0.9 - L * 0.12
        bpy.ops.mesh.primitive_grid_add(x_subdivisions=50, y_subdivisions=50, size=1.5, location=(0, 0, z))
        sh = bpy.context.active_object
        vg = sh.vertex_groups.new(name="pin")
        vg.add([v.index for v in sh.data.vertices if max(abs(v.co.x), abs(v.co.y)) > 0.74], 1.0, "REPLACE")
        m = kit.mat_for(pal, L + 2, "plastic", f"sh{L}")
        m.use_backface_culling = False
        bl.assign(sh, m)
        bl.smooth(sh)
        cl = sh.modifiers.new("cloth", "CLOTH")
        s = cl.settings
        s.quality = 12
        s.mass = 0.1
        s.tension_stiffness = 40
        s.bending_stiffness = 0.2
        s.vertex_group_mass = "pin"
        cl.collision_settings.distance_min = 0.012
        cl.point_cache.frame_end = frames
        sh.modifiers.new("t", "SOLIDIFY").thickness = 0.006
        sheets.append(sh)
    # the ball: kinematic free fall onto the sheet, then it rides the sheet's dip
    # (cloth cannot push a rigid body back, so the motion uses the analytic spring of the sheet)
    mass = shot["mass"]
    br = 0.15
    ball = kit.sphere(br, (0, 0, 2.2))
    bl.assign(ball, bl.textured("b", P["ball"]) if P["ball"] != "glossy" else kit.mat_for(pal, shot["i"], "glossy", "b"))
    bl.collider(ball, thickness=0.01)
    z_top = 0.9 + br + 0.01
    t_hit = math.sqrt(2 * (2.2 - z_top) / 9.81)
    v_hit = 9.81 * t_hit
    k = 4000.0 * P["layers"]
    w = math.sqrt(k / max(mass, 0.05))
    depth = min(0.75, v_hit / w + mass * 9.81 / k)
    zeta = 0.18
    for f in range(1, frames + 1):
        t = (f - 1) / 30
        if t < t_hit:
            z = 2.2 - 0.5 * 9.81 * t * t
        else:
            tt = t - t_hit
            sag = mass * 9.81 / k
            z = z_top - sag - (depth - sag) * math.exp(-zeta * w * tt) * math.sin(w * tt + 1e-6) - sag * (1 - math.exp(-zeta * w * tt))
            z = max(z, 0.15 + br)
        ball.location.z = z
        ball.keyframe_insert("location", frame=f)
    kit.cam((0.4, -3.8, 1.5), (0, 0, 0.8), lens=42)
    return {"track": [], "events": [{"t": t_hit, "kind": "thud" if mass > 5 else "rubber", "intensity": min(1, 0.2 + math.log10(mass + 1) / 3)}]}
