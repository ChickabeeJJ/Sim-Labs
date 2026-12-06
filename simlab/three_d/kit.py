"""Shared building blocks for staged 3D templates (runs inside Blender)."""
import math

PALS = [
    {"bg": "#d9d9de", "cols": ["#ff5e78", "#ff9a5c", "#ffd25c", "#7ee08a", "#59c3ff", "#9b7bff"]},
    {"bg": "#1b1c22", "cols": ["#ff6fa3", "#ff9f4a", "#ffd85e", "#5ee6c9", "#4aa8ff", "#a77bff"], "dark": True},
    {"bg": "#efe7dc", "cols": ["#e76f51", "#f4a261", "#e9c46a", "#8ab17d", "#2a9d8f", "#264653"]},
    {"bg": "#e3ad7a", "cols": ["#3d5a80", "#98c1d9", "#e0fbfc", "#ee6c4d", "#293241", "#f2cc8f"]},
    {"bg": "#e9b8cf", "cols": ["#5b2a86", "#9a48d0", "#2ec4b6", "#ff9f1c", "#e71d36", "#011627"]},
    {"bg": "#9fb7c2", "cols": ["#f94144", "#f3722c", "#f9c74f", "#90be6d", "#43aa8b", "#577590"]},
    {"bg": "#b8b8bb", "cols": ["#e8b04a", "#e9ecf0", "#c9ccd2", "#b87333", "#e8b04a", "#e9ecf0"], "metal": True},
]


def pal_param(rng):
    return int(rng.integers(len(PALS)))


def setup(P, shot, quality, samples=14, light=None, **studio_kw):
    from simlab.three_d import bl
    pal = PALS[P.get("pal", 0) % len(PALS)]
    bl.reset(frames=shot["frames"], samples=samples, quality=quality)
    dark = pal.get("dark", False)
    bl.studio(pal["bg"], light=light or ("dramatic" if dark else "soft"), **studio_kw)
    return pal


def stage_color(pal, i):
    return pal["cols"][i % len(pal["cols"])]


def mat_for(pal, i, kind="glossy", name="m"):
    from simlab.three_d import bl
    if pal.get("metal"):
        return bl.textured(f"{name}{i}", ["gold", "chrome", "brushed", "gold", "chrome", "brushed"][i % 6])
    return bl.material(f"{name}{i}", stage_color(pal, i), kind)


def floor_col(size=60, friction=0.6, collision=False):
    from simlab.three_d import bl
    f = bl.box("floor_col", (size, size, 1), (0, 0, -0.5))
    f.hide_render = True
    bl.rb_add(f, "PASSIVE", "BOX", friction=friction)
    if collision:
        bl.collider(f)
    return f


def ramp(width=0.8, height=1.4, length=1.6, thick=0.12, name="ramp", x0=0.0):
    """Quarter-pipe ramp: steep at the top, flat at the bottom (curve in the x-z plane)."""
    import bpy
    # quarter circle: starts steep at (x0-length, height), ends flat at (x0, 0)
    prof = [(x0 - length * math.cos(i / 32 * math.pi / 2), height * (1 - math.sin(i / 32 * math.pi / 2)) + 0.0)
            for i in range(33)]
    verts, faces = [], []
    for y in (-width / 2, width / 2):
        for (x, z) in prof:
            verts.append((x, y, z))
    n = len(prof)
    for j in range(n - 1):
        faces.append((j, j + 1, n + j + 1, n + j))
    me = bpy.data.meshes.new(name)
    me.from_pydata(verts, [], faces)
    o = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(o)
    sol = o.modifiers.new("t", "SOLIDIFY")
    sol.thickness = thick
    sol.offset = -1
    bpy.context.view_layer.objects.active = o
    o.select_set(True)
    bpy.ops.object.modifier_apply(modifier="t")
    for p in me.polygons:
        p.use_smooth = True
    return o, prof[5], prof[-1]      # start point sits a little way down the curve so it rolls


def stairs(n=6, step_w=0.35, step_h=0.22, width=1.2, name="step"):
    from simlab.three_d import bl
    out = []
    for i in range(n):
        h = step_h * (n - i)
        out.append(bl.box(f"{name}{i}", (step_w, width, h), (i * step_w, 0, h / 2), bevel=0.01))
    return out


def bowl(r=0.9, name="bowl", thick=0.04):
    import bpy
    import bmesh
    bpy.ops.mesh.primitive_uv_sphere_add(radius=r, segments=64, ring_count=32, location=(0, 0, r))
    o = bpy.context.active_object
    bpy.ops.object.mode_set(mode="EDIT")
    bm = bmesh.from_edit_mesh(o.data)
    top = [f for f in bm.faces if f.calc_center_median().z > -r * 0.15]
    bmesh.ops.delete(bm, geom=top, context="FACES")
    bmesh.update_edit_mesh(o.data)
    bpy.ops.object.mode_set(mode="OBJECT")
    sol = o.modifiers.new("t", "SOLIDIFY")
    sol.thickness = thick
    bpy.ops.object.modifier_apply(modifier="t")
    for p in o.data.polygons:
        p.use_smooth = True
    return o


def sphere(r, loc, name="ball", seg=32):
    import bpy
    from simlab.three_d import bl
    bpy.ops.mesh.primitive_uv_sphere_add(radius=r, segments=seg, ring_count=seg // 2, location=loc)
    o = bpy.context.active_object
    o.name = name
    bl.smooth(o)
    return o


def cam(loc, target, lens=50):
    from simlab.three_d import bl
    return bl.camera(loc, target, lens=lens)


def frame(xmin, xmax, zmin, zmax, lens=40, side=0.0, tilt=0.16, text_room=0.22, y_depth=0.0):
    """Camera that fits the action box [x, z] in the 9:16 frame (looking along +y), leaving
    the top `text_room` of the frame free for the stage label."""
    W = xmax - xmin
    H = (zmax - zmin) / (1 - text_room)
    hv = math.atan(18 / lens)
    hh = math.atan(18 * 9 / 16 / lens)
    dist = max(W / 2 / math.tan(hh), H / 2 / math.tan(hv)) * 1.1 + y_depth
    cx = (xmin + xmax) / 2
    cz = zmin + H / 2 - 0.02
    return cam((cx + side * dist, -dist, cz + tilt * dist), (cx, 0, cz), lens=lens)


def on_ramp(pt, x0, height, r, lift=0.0):
    """Centre for a ball of radius r resting on the ramp surface point `pt`
    (offset along the surface normal, which points at the arc centre (x0, height))."""
    nx, nz = x0 - pt[0], height - pt[1]
    d = math.hypot(nx, nz) or 1.0
    return (pt[0] + nx / d * (r + 0.004), 0.0, pt[1] + nz / d * (r + 0.004) + lift)


def track(prof, width=0.6, thick=0.08, name="track"):
    """Solid sheet swept along an x-z profile (list of points, left to right)."""
    import bpy
    verts, faces = [], []
    for y in (-width / 2, width / 2):
        for (x, z) in prof:
            verts.append((x, y, z))
    n = len(prof)
    for j in range(n - 1):
        faces.append((j, j + 1, n + j + 1, n + j))
    me = bpy.data.meshes.new(name)
    me.from_pydata(verts, [], faces)
    o = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(o)
    sol = o.modifiers.new("t", "SOLIDIFY")
    sol.thickness = thick
    sol.offset = -1
    bpy.ops.object.select_all(action="DESELECT")
    bpy.context.view_layer.objects.active = o
    o.select_set(True)
    bpy.ops.object.modifier_apply(modifier="t")
    for p in me.polygons:
        p.use_smooth = True
    return o


def on_profile(prof, i, r):
    """Centre of a ball of radius r resting on profile point i (offset along the upward normal)."""
    a, b = prof[max(i - 1, 0)], prof[min(i + 1, len(prof) - 1)]
    tx, tz = b[0] - a[0], b[1] - a[1]
    d = math.hypot(tx, tz) or 1.0
    nx, nz = -tz / d, tx / d
    if nz < 0:
        nx, nz = -nx, -nz
    return (prof[i][0] + nx * (r + 0.004), 0.0, prof[i][1] + nz * (r + 0.004))
