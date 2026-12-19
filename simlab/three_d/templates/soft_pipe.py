"""Sphere x pipe, 0% to 100% soft: the same jelly ball drops onto a glass pipe that is far too
narrow for it. Rigid, it just sits on the mouth; softer, it squeezes in and gets stuck; softest,
it slips all the way through and plops out the bottom. Recreates the "0% vs 100% Sphere x Pipe
Soft Body Simulation" format (many 3D channels, Nov-Dec 2026) with our own scene. The ball keeps
its volume: the part above the mouth, the plug inside the pipe and the blob below are solved
from volume conservation every frame (kinematic model, no solver)."""
import math

NAME = "soft_pipe"
DIRECT = True
FPS = 30
LEVELS = [0, 25, 50, 75, 100]
R0 = 0.17                 # ball radius (m)
LP = 0.62                 # pipe length (m)
STAGE_S = 4.0


def sample_params(rng):
    return {"col": str(rng.choice(["#ff3b6b", "#ffb21e", "#22c3ff", "#7dff4f", "#b05cff", "#ff6a2a"])),
            "rp": float(rng.uniform(0.4, 0.5)), "bg": str(rng.choice(["#d9d9de", "#c9c7c2", "#1b1c22", "#b8b8bb"])),
            "pipe": str(rng.choice(["glass", "glass", "tinted"])), "cam_side": float(rng.uniform(-0.35, 0.35)),
            "look": str(rng.choice(["jelly", "glossy", "jelly"]))}


def plan(P):
    return [{"frames": int(STAGE_S * FPS) + (45 if lv == 100 else 0), "label": f"{lv}% Soft", "sub": "", "level": lv}
            for lv in LEVELS]


def facts(P):
    return {"levels": LEVELS, "stages": [f"{lv}% soft" for lv in LEVELS], "topic": "soft body", "shape": "sphere",
            "obstacle": "pipe"}


def _state(P, lv, t):
    """(z_top_of_pipe frame of reference) -> dict with cap/inside/blob geometry at time t."""
    rp = P["rp"] * R0
    A = math.pi * rp * rp
    V0 = 4 / 3 * math.pi * R0 ** 3
    mouth = 1.0                                      # pipe top height (m); bottom at mouth - LP
    drop = 0.55
    g = 9.81
    t_hit = math.sqrt(2 * drop / g)
    s = lv / 100.0
    rest_c = mouth + math.sqrt(max(R0 * R0 - rp * rp, 0))  # centre height when resting on the mouth
    out = {"q": 0.0, "squash": 1.0}
    if t < t_hit:
        out["cap_c"] = rest_c + drop - 0.5 * g * t * t
        return out
    tc = t - t_hit
    # squash on impact: stiffer = smaller, quicker wobble
    amp = 0.06 + 0.22 * s
    out["squash"] = 1 - amp * math.exp(-tc * (9 - 5 * s)) * math.cos(tc * (26 - 12 * s))
    Qtot = V0 + A * LP
    if s == 0:
        q = 0.0
        bounce = 0.05 * math.exp(-tc * 6) * abs(math.sin(tc * 14))
        out["cap_c"] = rest_c + bounce
        out["q"] = 0.0
        return out
    if s <= 0.5:
        qmax = {0.25: 0.22, 0.5: 0.62}[s] * V0
        q = qmax * (1 - math.exp(-tc / (0.35 + 0.4 * s)))
    else:
        T = {0.75: 2.6, 1.0: 1.15}[s]
        u = min(1.0, tc / T)
        q = Qtot * (u ** 1.5)
        if u >= 1.0:
            q = Qtot
    out["q"] = q
    Vcap = max(0.0, V0 - q)
    Vblob = max(0.0, q - A * LP)
    Vin = V0 - Vcap - Vblob
    a = (3 * Vcap / (4 * math.pi)) ** (1 / 3) if Vcap > 1e-9 else 0.0
    b = (3 * Vblob / (4 * math.pi)) ** (1 / 3) if Vblob > 1e-9 else 0.0
    out["cap_r"] = a
    out["cap_c"] = mouth + math.sqrt(max(a * a - rp * rp, 0.0)) if a > 0 else None
    top = mouth if Vcap > 0 else mouth - (q - V0) / A
    out["in_top"] = top
    out["in_bot"] = top - Vin / A if Vin > 1e-9 else top
    out["blob_r"] = b
    bottom = mouth - LP
    if b > 0:
        if q < Qtot:
            out["blob_c"] = bottom - math.sqrt(max(b * b - rp * rp, 0.0)) * 0.9
        else:
            # fully out: falls to the floor and settles with a squishy wobble
            T = {0.75: 2.6, 1.0: 1.15}[s]
            tf = tc - T
            z0 = bottom - math.sqrt(max(b * b - rp * rp, 0.0)) * 0.9
            z = z0 - 0.5 * g * tf * tf
            if z <= b:
                t_land = math.sqrt(2 * (z0 - b) / g)
                tl = tf - t_land
                out["blob_sq"] = 1 - 0.35 * math.exp(-tl * 4) * math.cos(tl * 18)
                z = b * out["blob_sq"]
            out["blob_c"] = z
    return out


def build(P, shot, quality):
    import bpy
    from simlab.three_d import bl
    lv = shot["level"]
    F = shot["frames"]
    bl.reset(frames=F, samples=24, quality=quality)
    dark = P["bg"] == "#1b1c22"
    bl.studio(P["bg"], light="dramatic" if dark else "soft", world_strength=0.5)
    rp = P["rp"] * R0
    mouth = 1.0
    # glass pipe on a chrome stand
    tint = "#cfe8ff" if P["pipe"] == "tinted" else "#f4f8ff"
    gm = bl.glass_material("pipe", tint=tint, edge="#a9c8ff", density=1.6)
    bpy.ops.mesh.primitive_cylinder_add(radius=rp + 0.012, depth=LP, vertices=96, location=(0, 0, mouth - LP / 2))
    outer = bpy.context.active_object
    bpy.ops.mesh.primitive_cylinder_add(radius=rp, depth=LP + 0.1, vertices=96, location=(0, 0, mouth - LP / 2))
    inner = bpy.context.active_object
    mod = outer.modifiers.new("hole", "BOOLEAN")
    mod.object = inner
    mod.operation = "DIFFERENCE"
    bpy.context.view_layer.objects.active = outer
    bpy.ops.object.modifier_apply(modifier="hole")
    bpy.data.objects.remove(inner)
    bv = outer.modifiers.new("bev", "BEVEL")
    bv.width = 0.004
    bv.segments = 2
    bl.smooth(outer)
    bl.assign(outer, gm)
    chrome = bl.textured("stand", "chrome")
    bpy.ops.mesh.primitive_torus_add(major_radius=rp + 0.014, minor_radius=0.009, location=(0, 0, mouth - LP + 0.03),
                                     major_segments=64, minor_segments=12)
    bl.assign(bpy.context.active_object, chrome)
    for sx in (-1, 1):
        leg = bl.box("leg", (0.02, 0.02, mouth - LP + 0.03), (sx * (rp + 0.03), 0, (mouth - LP + 0.03) / 2))
        bl.assign(leg, chrome)
    # ball parts: cap (above the mouth), plug (inside), blob (below)
    kind = "jelly" if P["look"] == "jelly" else "glossy"
    m = bl.material("ball", P["col"], kind)
    bpy.ops.mesh.primitive_uv_sphere_add(radius=1.0, segments=64, ring_count=32)
    cap = bpy.context.active_object
    bl.smooth(cap)
    bl.assign(cap, m)
    bpy.ops.mesh.primitive_cylinder_add(radius=1.0, depth=1.0, vertices=64)
    plug = bpy.context.active_object
    bl.smooth(plug)
    bl.assign(plug, m)
    bpy.ops.mesh.primitive_uv_sphere_add(radius=1.0, segments=64, ring_count=32)
    tip = bpy.context.active_object
    bl.smooth(tip)
    bl.assign(tip, m)
    bpy.ops.mesh.primitive_uv_sphere_add(radius=1.0, segments=64, ring_count=32)
    blob = bpy.context.active_object
    bl.smooth(blob)
    bl.assign(blob, m)
    events = []
    hit_done = out_done = land_done = False

    def apply(scene, *a):
        f = scene.frame_current + scene.frame_subframe - 1
        t = f / FPS
        s_ = _state(P, lv, t)
        far = (0, 0, -50)
        if s_.get("cap_c") is not None and s_.get("cap_r", R0) > 0.004:
            r = s_.get("cap_r", R0)
            sq = s_["squash"]
            cap.location = (0, 0, s_["cap_c"] - r * (1 - sq))
            cap.scale = (r / sq ** 0.5, r / sq ** 0.5, r * sq)
        else:
            cap.location = far
        if s_["q"] > 0 and s_.get("in_top", 0) - s_.get("in_bot", 0) > 0.002:
            L = s_["in_top"] - s_["in_bot"]
            plug.location = (0, 0, (s_["in_top"] + s_["in_bot"]) / 2)
            plug.scale = (rp * 0.985, rp * 0.985, L)
            tip.location = (0, 0, s_["in_bot"])
            tip.scale = (rp * 0.985, rp * 0.985, rp * 0.6)
        else:
            plug.location = far
            tip.location = far
        if s_.get("blob_r", 0) > 0.004 and s_.get("blob_c") is not None:
            b = s_["blob_r"]
            sq = s_.get("blob_sq", 1.0)
            blob.location = (0, 0, s_["blob_c"])
            blob.scale = (b / sq ** 0.5, b / sq ** 0.5, b * sq)
        else:
            blob.location = far

    bpy.app.handlers.frame_change_pre.clear()
    bpy.app.handlers.frame_change_pre.append(apply)
    apply(bpy.context.scene)
    # sound: impact, squeeze, plop
    g = 9.81
    t_hit = math.sqrt(2 * 0.55 / g)
    events.append({"t": t_hit, "kind": "thud" if lv == 0 else "squish", "intensity": 0.8})
    if lv >= 25:
        events.append({"t": t_hit + 0.3, "kind": "squish", "intensity": 0.4})
    if lv >= 75:
        T = {75: 2.6, 100: 1.15}[lv]
        events.append({"t": t_hit + T, "kind": "pop", "intensity": 0.6, "pitch": 420.0})
        z0 = mouth - LP
        events.append({"t": t_hit + T + math.sqrt(2 * max(0.05, z0 - 0.12) / g), "kind": "squish", "intensity": 0.9})
    bl.camera((P["cam_side"], -3.3, 0.95), (0, 0, 0.62), lens=50)
    return {"track": [], "events": events}
