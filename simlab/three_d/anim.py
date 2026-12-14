"""Helpers for 3D templates whose motion is computed in Python (2.5D ball physics from the C
engine, analytic keyframes) and replayed in Blender through a frame handler.

The handler interpolates between stored frames using the sub-frame Cycles asks for, so motion
blur stays correct. Objects that are not alive in a frame are parked far below the floor."""
import math

PARK = (0.0, 0.0, -50.0)


def px_to_m(x, y, scale=1 / 1000.0, x0=540.0, y_floor=1800.0):
    """2D sim pixels (y down) -> metres in the x-z plane (z up, floor at z=0)."""
    return (x - x0) * scale, (y_floor - y) * scale


def drive(objs, track, alive=None, rot=None, extra=None):
    """objs: list of n objects. track: (F, n, 3) positions (numpy or nested lists).
    alive: optional (F, n) bool. rot: optional (F, n, 3) euler. extra(frame_float): callback."""
    import bpy
    F = len(track)

    def apply(scene, *a):
        f = scene.frame_current + scene.frame_subframe - 1          # 0-based float frame
        f = max(0.0, min(F - 1.0, f))
        i0 = int(math.floor(f))
        i1 = min(F - 1, i0 + 1)
        u = f - i0
        p0, p1 = track[i0], track[i1]
        for k, o in enumerate(objs):
            if alive is not None and not alive[i0][k]:
                o.location = PARK
                continue
            if alive is not None and not alive[i1][k]:
                u2 = 0.0
            else:
                u2 = u
            o.location = (p0[k][0] + (p1[k][0] - p0[k][0]) * u2, p0[k][1] + (p1[k][1] - p0[k][1]) * u2,
                          p0[k][2] + (p1[k][2] - p0[k][2]) * u2)
            if rot is not None:
                r0, r1 = rot[i0][k], rot[i1][k]
                o.rotation_euler = (r0[0] + (r1[0] - r0[0]) * u2, r0[1] + (r1[1] - r0[1]) * u2, r0[2] + (r1[2] - r0[2]) * u2)
        if extra is not None:
            extra(f)

    bpy.app.handlers.frame_change_pre.clear()
    bpy.app.handlers.frame_change_pre.append(apply)
    apply(bpy.context.scene)


def sphere_mesh(name, r, seg=24):
    """A shared UV-sphere mesh (smooth) to link many objects to."""
    import bpy
    bpy.ops.mesh.primitive_uv_sphere_add(radius=r, segments=seg, ring_count=max(8, seg // 2), location=PARK)
    o = bpy.context.active_object
    o.name = name
    for p in o.data.polygons:
        p.use_smooth = True
    return o


def clones(src, n, name, mats=None):
    """n linked copies of src (shared mesh). mats: optional list of materials per copy (object-level)."""
    import bpy
    out = []
    for k in range(n):
        o = src.copy()
        o.name = f"{name}{k}"
        bpy.context.scene.collection.objects.link(o)
        if mats is not None:
            o.material_slots[0].link = "OBJECT"
            o.material_slots[0].material = mats[k]
        out.append(o)
    src.hide_render = True
    src.location = PARK
    return out


def no_motion_blur():
    import bpy
    bpy.context.scene.render.use_motion_blur = False


def glass_case(name, pts, depth, thick=0.008, z0=0.0, mat=None):
    """Clear acrylic walls along a 2D polyline pts [(x, z)] extruded in y by `depth` (front + back
    panes are separate thin boxes). Returns objects."""
    import bpy
    from simlab.three_d import bl
    m = mat or bl.glass_material(f"{name}_glass", tint="#f4f8ff", edge="#cfe0ff", density=2.0)
    objs = []
    for k in range(len(pts) - 1):
        (x0, z0_), (x1, z1) = pts[k], pts[k + 1]
        L = math.hypot(x1 - x0, z1 - z0_)
        o = bl.box(f"{name}_w{k}", (L + thick, depth + 2 * thick, thick * 1.6), ((x0 + x1) / 2, 0, (z0_ + z1) / 2))
        o.rotation_euler = (0, -math.atan2(z1 - z0_, x1 - x0), 0)
        bl.assign(o, m)
        objs.append(o)
    return objs
