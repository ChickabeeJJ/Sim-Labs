"""Paper-folding (dragon) curve unfolding iteration by iteration as a glossy
tube lying on a studio floor. Fully procedural: no physics, exact geometry."""
import math

NAME = "dragon"
DIRECT = True   # procedural, no physics: render directly
FPS = 30

PALETTES = [
    {"bg": "#16171c", "ramp": ["#ff3d7f", "#ff9e3d", "#ffe23d", "#3dffb0", "#3db4ff", "#a03dff"]},
    {"bg": "#e9e9ee", "ramp": ["#264653", "#2a9d8f", "#e9c46a", "#f4a261", "#e76f51"]},
    {"bg": "#0f1424", "ramp": ["#4cc9f0", "#4361ee", "#7209b7", "#f72585"]},
    {"bg": "#f3efe8", "ramp": ["#ff595e", "#ffca3a", "#8ac926", "#1982c4", "#6a4c93"]},
    {"bg": "#111111", "ramp": ["#d4af37", "#f9e79f", "#d4af37"]},
]


def sample_params(rng):
    return {"iters": int(rng.choice([11, 12, 13])), "angle": 90.0,
            "palette": int(rng.integers(len(PALETTES))), "material": str(rng.choice(["glossy", "metal", "ceramic"])),
            "thickness": float(rng.uniform(0.28, 0.4)), "tilt": float(rng.uniform(50, 68)),
            "spin": float(rng.uniform(-25, 25))}


def schedule(P):
    """(start_s, end_s) for each fold. Early folds are quick, later ones slower."""
    n = P["iters"]
    t, out = 0.8, []
    for k in range(n):
        d = 0.55 + 1.05 * (k / max(1, n - 1)) ** 1.3
        out.append((t, t + d))
        t += d + 0.12
    return out, t + 1.6


def plan(P):
    sched, total = schedule(P)
    return [{"frames": int(total * FPS), "label": "", "sub": "", "single": True}]


def facts(P):
    return {"iterations": P["iters"], "angle": P["angle"], "segments": 2 ** P["iters"]}


def curve_points(P, t):
    """Points of the curve at time t (seconds)."""
    sched, _ = schedule(P)
    pts = [(0.0, 0.0), (1.0, 0.0)]
    ang = math.radians(P["angle"])
    for (a, b) in sched:
        if t <= a:
            break
        f = min(1.0, (t - a) / (b - a))
        f = f * f * (3 - 2 * f)  # smoothstep
        th = -ang * f
        px, py = pts[-1]
        c, s = math.cos(th), math.sin(th)
        new = []
        for (x, y) in reversed(pts[:-1]):
            dx, dy = x - px, y - py
            new.append((px + c * dx - s * dy, py + s * dx + c * dy))
        pts = pts + new
    return pts


def events(P):
    from simlab.common.music import scale_freq
    sched, total = schedule(P)
    ev = []
    for k, (a, b) in enumerate(sched):
        ev.append({"t": a, "kind": "whoosh", "intensity": 0.35 + 0.05 * k})
        ev.append({"t": b, "kind": "note", "timbre": "bell", "intensity": 0.75,
                   "pitch": scale_freq(k + 2, 196.0, "pentatonic")})
    ev.append({"t": sched[-1][1] + 0.05, "kind": "note", "timbre": "bell", "intensity": 1, "pitch": scale_freq(12, 196.0, "pentatonic")})
    return ev


def build(P, shot, quality):
    import bpy
    import numpy as np
    from mathutils import Vector
    from simlab.three_d import bl

    pal = PALETTES[P["palette"]]
    frames = shot["frames"]
    bl.reset(frames=frames, samples=40, quality=quality, motion_blur=False)
    dark = pal["bg"] < "#5"
    bl.studio(pal["bg"], light="sun_dark" if dark else "sun", size=300, back_y=200, world_strength=0.5)

    me = bpy.data.meshes.new("dragon")
    obj = bpy.data.objects.new("dragon", me)
    bpy.context.scene.collection.objects.link(obj)

    ng = bpy.data.node_groups.new("tube", "GeometryNodeTree")
    ng.interface.new_socket(name="Geometry", in_out="INPUT", socket_type="NodeSocketGeometry")
    ng.interface.new_socket(name="Geometry", in_out="OUTPUT", socket_type="NodeSocketGeometry")
    n_in = ng.nodes.new("NodeGroupInput")
    n_out = ng.nodes.new("NodeGroupOutput")
    m2c = ng.nodes.new("GeometryNodeMeshToCurve")
    circ = ng.nodes.new("GeometryNodeCurvePrimitiveCircle")
    circ.inputs["Resolution"].default_value = 10
    radius_node = circ.inputs["Radius"]
    c2m = ng.nodes.new("GeometryNodeCurveToMesh")
    if "Fill Caps" in c2m.inputs:
        c2m.inputs["Fill Caps"].default_value = True
    smooth = ng.nodes.new("GeometryNodeSetShadeSmooth")
    setmat = ng.nodes.new("GeometryNodeSetMaterial")
    mat = bl.gradient_curve_material("dragon_mat", pal["ramp"], P["material"])
    setmat.inputs["Material"].default_value = mat
    L = ng.links
    L.new(n_in.outputs[0], m2c.inputs["Mesh"])
    L.new(m2c.outputs["Curve"], c2m.inputs["Curve"])
    L.new(circ.outputs["Curve"], c2m.inputs["Profile Curve"])
    L.new(c2m.outputs["Mesh"], smooth.inputs["Geometry"])
    L.new(smooth.outputs["Geometry"], setmat.inputs["Geometry"])
    L.new(setmat.outputs["Geometry"], n_out.inputs[0])
    gn = obj.modifiers.new("tube", "NODES")
    gn.node_group = ng

    cam = bl.camera((0, -10, 10), (0, 0, 0), lens=50)
    final = curve_points(P, 1e9)
    seg = 0.18                    # world length of one segment at the final iteration
    tilt = math.radians(P["tilt"])
    spin = math.radians(P["spin"])

    def update(frame):
        t = (frame - 1) / FPS
        pts = np.array(curve_points(P, t))
        n = len(pts)
        # world scale: one unit segment = seg metres; tube radius scales with zoom so it stays readable
        ctr = (pts.min(0) + pts.max(0)) / 2
        ext = max(np.ptp(pts[:, 0]), np.ptp(pts[:, 1]), 1.0)
        w = (pts - ctr) * seg
        c, s = math.cos(spin), math.sin(spin)
        xy = np.stack([c * w[:, 0] - s * w[:, 1], s * w[:, 0] + c * w[:, 1]], 1)
        r = seg * P["thickness"] * 0.5 * max(1.0, (ext / 20) ** 0.72)
        co = np.zeros((n, 3))
        co[:, :2] = xy
        co[:, 2] = r
        me.clear_geometry()
        me.vertices.add(n)
        me.vertices.foreach_set("co", co.ravel())
        me.edges.add(n - 1)
        ev = np.stack([np.arange(n - 1), np.arange(1, n)], 1).ravel()
        me.edges.foreach_set("vertices", ev)
        attr = me.attributes.new("grad", "FLOAT", "POINT")
        attr.data.foreach_set("value", np.linspace(0, 1, n))
        me.update()
        radius_node.default_value = r
        # camera: fit the current extent (smoothly) at a fixed tilt
        wx = np.ptp(xy[:, 0]) + 4 * r
        hy = (np.ptp(xy[:, 1]) + 4 * r) * math.sin(tilt)
        hfov = 2 * math.atan(18 * 9 / 16 / 50)
        vfov = 2 * math.atan(18 / 50)
        dist = max(wx / 2 / math.tan(hfov / 2), hy / 2 / math.tan(vfov / 2), 0.8) * 1.18
        target = Vector((0, 0, 0))
        cam.location = Vector((0, -dist * math.cos(tilt), dist * math.sin(tilt)))
        bl.look_at(cam, target)
        cam.data.clip_end = dist * 4 + 50

    bl.frame_change_handler(update)
    update(1)
    return {"track": [], "sound": None, "events": events(P)}


def hud(P, shot, t):
    sched, _ = schedule(P)
    k = sum(1 for (a, b) in sched if t >= b)
    items = [(f"{2 ** k:,} segment{'s' if k else ''}", 250, 84), (f"fold {k} of {len(sched)}", 345, 44)]
    if P["angle"] != 90:
        items.append((f"folded at {int(P['angle'])}°", 1760, 44))
    return items
