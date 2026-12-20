"""Blender helpers (runs inside Blender's Python). Studio, materials, camera,
rigid bodies, and physics->sound event extraction."""
from __future__ import annotations

import colorsys
import math
import random

import bpy
import bmesh
from mathutils import Vector

FPS = 30


# ------------------------------------------------------------------ scene
def reset(fps=FPS, frames=120, samples=48, motion_blur=True, quality="final"):
    # CPU-only CI runners: render at 720x1280 with few samples + OIDN (albedo/normal
    # guided) and upscale in the assembler. ~5-8 s/frame on 4 vCPU.
    samples = min(samples, 14)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    sc.render.engine = "CYCLES"
    sc.cycles.device = "CPU"
    sc.cycles.samples = samples if quality == "final" else 8
    sc.cycles.use_adaptive_sampling = True
    sc.cycles.adaptive_threshold = 0.06
    sc.cycles.adaptive_min_samples = 4
    sc.cycles.use_denoising = True
    try:
        sc.cycles.denoiser = "OPENIMAGEDENOISE"
    except Exception:
        pass
    sc.cycles.max_bounces = 5
    sc.cycles.diffuse_bounces = 2
    sc.cycles.glossy_bounces = 2
    sc.cycles.transmission_bounces = 5
    sc.cycles.transparent_max_bounces = 4
    sc.cycles.volume_bounces = 0
    try:
        sc.cycles.use_fast_gi = True
        sc.cycles.fast_gi_method = "REPLACE"
        sc.cycles.ao_bounces_render = 3
        sc.world.light_settings.distance = 2.0 if sc.world else None
    except Exception:
        pass
    try:
        sc.cycles.denoising_input_passes = "RGB_ALBEDO_NORMAL"
        sc.cycles.denoising_prefilter = "ACCURATE"
        sc.cycles.denoising_quality = "HIGH"
    except Exception:
        pass
    sc.cycles.caustics_reflective = False
    sc.cycles.caustics_refractive = False
    sc.cycles.blur_glossy = 1.0
    try:
        sc.cycles.use_light_tree = True
    except Exception:
        pass
    sc.render.resolution_x, sc.render.resolution_y = 720, 1280
    sc.render.resolution_percentage = 100 if quality == "final" else 50
    sc.render.fps = fps
    sc.frame_start, sc.frame_end = 1, frames
    sc.render.use_motion_blur = motion_blur
    sc.render.motion_blur_shutter = 0.35
    sc.render.image_settings.file_format = "PNG"
    sc.render.image_settings.color_mode = "RGB"
    sc.render.image_settings.compression = 15
    sc.render.use_persistent_data = True
    sc.render.threads_mode = "AUTO"
    try:
        sc.view_settings.view_transform = "AgX"
        sc.view_settings.look = "AgX - Medium High Contrast"
    except Exception:
        try:
            sc.view_settings.view_transform = "Filmic"
            sc.view_settings.look = "Medium High Contrast"
        except Exception:
            pass
    sc.unit_settings.system = "METRIC"
    sc.gravity = (0, 0, -9.81)
    return sc


def hex_rgba(h, a=1.0):
    h = h.lstrip("#")
    srgb = [int(h[i: i + 2], 16) / 255 for i in (0, 2, 4)]
    lin = [c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4 for c in srgb]
    return (*lin, a)


def hsv_rgba(h, s, v):
    r, g, b = colorsys.hsv_to_rgb(h % 1, s, v)
    lin = [c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4 for c in (r, g, b)]
    return (*lin, 1.0)


# AgX (our view transform) rolls bright, saturated colours off towards white, so a #59c3ff ball
# came out baby blue. Coloured materials (balls, marbles, blocks) are pushed to near-full
# saturation and slightly darker so they stay vivid after the tone curve. Greys, whites, pale
# tints and dark/brown props (s or v low) are left alone. Owner request 2026-12-19.
VIVID_SAT = 0.05      # remaining (1 - s) kept: s 0.7 -> 0.985, s 0.4 -> 0.97
VIVID_VAL = 0.72      # value multiplier for vivid colours (headroom under AgX's shoulder)


def vivid_rgba(col):
    """Linear RGBA -> linear RGBA with the vivid boost (no-op for neutral or dark colours)."""
    r, g, b = [max(0.0, min(1.0, c)) for c in col[:3]]
    srgb = [12.92 * c if c <= 0.0031308 else 1.055 * c ** (1 / 2.4) - 0.055 for c in (r, g, b)]
    h, s, v = colorsys.rgb_to_hsv(*srgb)
    if s < 0.22 or v < 0.5:
        return tuple(col)
    s = 1 - (1 - s) * VIVID_SAT
    v = v * VIVID_VAL
    r, g, b = colorsys.hsv_to_rgb(h, s, v)
    lin = [c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4 for c in (r, g, b)]
    return (*lin, col[3] if len(col) > 3 else 1.0)


# ------------------------------------------------------------------ materials
def _inp(node, names, value):
    for n in names if isinstance(names, (list, tuple)) else [names]:
        if n in node.inputs:
            node.inputs[n].default_value = value
            return True
    return False


def material(name, color="#ff6b6b", kind="plastic", rough=None, use_object_color=False, vivid=True):
    """kind: plastic | glossy | metal | jelly | glass | rubber | ceramic | stone | emission
    vivid: push coloured (non-grey) base colours to near-full saturation (see vivid_rgba)."""
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    bsdf = nt.nodes.get("Principled BSDF")
    col = hex_rgba(color) if isinstance(color, str) else color
    if vivid and kind != "metal":
        col = vivid_rgba(col)
    _inp(bsdf, "Base Color", col)
    presets = {
        "plastic": dict(rough=.32, metal=0, coat=.0),
        "glossy": dict(rough=.12, metal=0, coat=.6),
        "ceramic": dict(rough=.2, metal=0, coat=.9),
        "metal": dict(rough=.18, metal=1, coat=0),
        "rubber": dict(rough=.55, metal=0, coat=0),
        "stone": dict(rough=.75, metal=0, coat=0),
        "jelly": dict(rough=.08, metal=0, coat=.3),
        "glass": dict(rough=.0, metal=0, coat=0),
        "emission": dict(rough=.5, metal=0, coat=0),
    }[kind]
    _inp(bsdf, "Roughness", rough if rough is not None else presets["rough"])
    _inp(bsdf, "Metallic", presets["metal"])
    if presets["coat"]:
        _inp(bsdf, "Roughness", min(presets["rough"], 0.14) if rough is None else rough)
        _inp(bsdf, ["Specular IOR Level", "Specular"], 0.6)
    if kind == "jelly":
        # cheap jelly: glossy with soft sheen (subsurface random-walk is too slow on CPU)
        _inp(bsdf, ["Sheen Weight", "Sheen"], 0.4)
        _inp(bsdf, ["Specular IOR Level", "Specular"], 0.7)
    if kind == "glass":
        _inp(bsdf, ["Transmission Weight", "Transmission"], 1.0)
        _inp(bsdf, "IOR", 1.45)
    if kind == "emission":
        _inp(bsdf, ["Emission Color", "Emission"], col)
        _inp(bsdf, "Emission Strength", 4.0)
    if use_object_color:
        info = nt.nodes.new("ShaderNodeObjectInfo")
        if vivid and kind != "metal":
            # per-object colours (gradients across a pile of balls/blocks) get the same boost
            hs = nt.nodes.new("ShaderNodeHueSaturation")
            # the node works on linear values: object colours are already fairly saturated
            # there, so the darkening (sRGB value x VIVID_VAL ~ linear x VIVID_VAL^2.2) matters most
            _inp(hs, "Saturation", 2.2)
            _inp(hs, "Value", VIVID_VAL ** 2.2)
            nt.links.new(info.outputs["Color"], hs.inputs["Color"])
            nt.links.new(hs.outputs["Color"], bsdf.inputs["Base Color"])
        else:
            nt.links.new(info.outputs["Color"], bsdf.inputs["Base Color"])
    return m


def textured(name, kind, color=None, scale=6.0):
    """Studio 'luxe' materials: concrete, marble, gold, chrome, brushed (procedural, no image files)."""
    if kind == "gold":
        return material(name, color or "#e8b04a", "metal", rough=0.16)
    if kind == "chrome":
        return material(name, color or "#e9ecf0", "metal", rough=0.05)
    if kind == "brushed":
        return material(name, color or "#c9ccd2", "metal", rough=0.3)
    m = material(name, color or ("#a9a8a4" if kind == "concrete" else "#ecebe7"), "stone",
                 rough=0.8 if kind == "concrete" else 0.25)
    nt = m.node_tree
    bsdf = nt.nodes.get("Principled BSDF")
    tc = nt.nodes.new("ShaderNodeTexCoord")
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    if kind == "concrete":
        tex = nt.nodes.new("ShaderNodeTexNoise")
        tex.inputs["Scale"].default_value = scale * 4
        tex.inputs["Detail"].default_value = 12
        ramp.color_ramp.elements[0].color = hex_rgba(color or "#8f8e8a")
        ramp.color_ramp.elements[1].color = hex_rgba("#bdbcb7")
        bump = nt.nodes.new("ShaderNodeBump")
        bump.inputs["Strength"].default_value = 0.25
        nt.links.new(tex.outputs["Fac"], bump.inputs["Height"])
        nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
    else:  # marble veins
        tex = nt.nodes.new("ShaderNodeTexWave")
        tex.inputs["Scale"].default_value = scale * 0.6
        tex.inputs["Distortion"].default_value = 14
        tex.inputs["Detail"].default_value = 6
        ramp.color_ramp.elements[0].position = 0.0
        ramp.color_ramp.elements[0].color = hex_rgba("#6f6e6c")
        ramp.color_ramp.elements[1].position = 0.18
        ramp.color_ramp.elements[1].color = hex_rgba(color or "#f2f1ed")
    nt.links.new(tc.outputs["Object"], tex.inputs["Vector"])
    nt.links.new(tex.outputs[0] if kind == "marble" else tex.outputs["Fac"], ramp.inputs["Fac"])
    nt.links.new(ramp.outputs["Color"], bsdf.inputs["Base Color"])
    return m


def gradient_curve_material(name, colors, kind="glossy"):
    """Colour ramp along a curve/tube (uses the curve's 'spline parameter' via UV)."""
    m = material(name, colors[0], kind)
    nt = m.node_tree
    bsdf = nt.nodes.get("Principled BSDF")
    attr = nt.nodes.new("ShaderNodeAttribute")
    attr.attribute_name = "grad"
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    els = ramp.color_ramp.elements
    els[0].color = vivid_rgba(hex_rgba(colors[0]))
    els[1].color = vivid_rgba(hex_rgba(colors[-1]))
    for i, c in enumerate(colors[1:-1], 1):
        e = els.new(i / (len(colors) - 1))
        e.color = vivid_rgba(hex_rgba(c))
    nt.links.new(attr.outputs["Fac"], ramp.inputs["Fac"])
    nt.links.new(ramp.outputs["Color"], bsdf.inputs["Base Color"])
    return m


def assign(obj, mat):
    if obj.data.materials:
        obj.data.materials[0] = mat
    else:
        obj.data.materials.append(mat)


# ------------------------------------------------------------------ studio
def studio(bg="#d8d9de", floor_rough=0.6, light="soft", world_strength=0.35, size=30, back_y=6.0):
    """Seamless cyclorama (floor curving into a back wall) + 3-point area lights."""
    prof = []
    for i in range(20):
        prof.append((-size + i * (size + back_y) / 20, 0.0))
    R = 4.0
    for i in range(1, 17):
        a = (i / 16) * math.pi / 2
        prof.append((back_y + R * math.sin(a), R - R * math.cos(a)))
    for i in range(1, 8):
        prof.append((back_y + R, R + i * 3))
    verts, faces = [], []
    xs = [-size, size]
    for x in xs:
        for (y, z) in prof:
            verts.append((x, y, z))
    n = len(prof)
    for j in range(n - 1):
        faces.append((j, j + 1, n + j + 1, n + j))
    me = bpy.data.meshes.new("cyc")
    me.from_pydata(verts, [], faces)
    me.update()
    cyc = bpy.data.objects.new("cyclorama", me)
    bpy.context.scene.collection.objects.link(cyc)
    for p in me.polygons:
        p.use_smooth = True
    assign(cyc, material("backdrop", bg, "plastic", rough=floor_rough, vivid=False))

    world = bpy.data.worlds.new("world")
    bpy.context.scene.world = world
    world.use_nodes = True
    bgn = world.node_tree.nodes.get("Background")
    bgn.inputs[0].default_value = hex_rgba(bg)
    bgn.inputs[1].default_value = world_strength
    try:
        world.light_settings.distance = 3.0
    except Exception:
        pass

    def area(name, loc, power, size_, color=(1, 1, 1)):
        d = bpy.data.lights.new(name, "AREA")
        d.energy = power
        d.size = size_
        d.color = color
        o = bpy.data.objects.new(name, d)
        o.location = loc
        try:
            o.visible_camera = False      # light panels must never show up in frame
        except Exception:
            pass
        bpy.context.scene.collection.objects.link(o)
        look_at(o, (0, 0, 0.6))
        return o

    if light in ("sun", "sun_dark"):
        d = bpy.data.lights.new("sun", "SUN")
        d.energy = 3.2 if light == "sun" else 2.6
        d.angle = math.radians(6)
        o = bpy.data.objects.new("sun", d)
        o.rotation_euler = (math.radians(38), math.radians(8), math.radians(-35))
        bpy.context.scene.collection.objects.link(o)
        return cyc
    if light == "dramatic":
        area("key", (-4, -3, 6), 1800, 2.5)
        area("rim", (4, 4, 4), 900, 3, (0.85, 0.9, 1.0))
    else:
        area("key", (-4.5, -4, 6.5), 1400, 5)
        area("fill", (5, -3, 3), 450, 6, (0.95, 0.97, 1.0))
        area("rim", (2, 5, 5), 650, 4)
    return cyc


def look_at(obj, target):
    d = Vector(target) - obj.location
    obj.rotation_euler = d.to_track_quat("-Z", "Y").to_euler()


def camera(loc, target, lens=50, dof=None):
    cd = bpy.data.cameras.new("cam")
    cd.lens = lens
    cd.sensor_fit = "AUTO"
    cam = bpy.data.objects.new("cam", cd)
    bpy.context.scene.collection.objects.link(cam)
    cam.location = loc
    look_at(cam, target)
    bpy.context.scene.camera = cam
    if dof:
        cd.dof.use_dof = True
        cd.dof.focus_distance = (Vector(target) - Vector(loc)).length
        cd.dof.aperture_fstop = dof
    return cam


def key_cam(cam, frame, loc, target):
    cam.location = loc
    look_at(cam, target)
    cam.keyframe_insert("location", frame=frame)
    cam.keyframe_insert("rotation_euler", frame=frame)


# ------------------------------------------------------------------ meshes
def box(name, size, loc, bevel=0.0):
    bpy.ops.mesh.primitive_cube_add(size=1, location=loc)
    o = bpy.context.active_object
    o.name = name
    o.scale = size
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    if bevel > 0:
        mod = o.modifiers.new("bevel", "BEVEL")
        mod.width = bevel
        mod.segments = 2
        mod.limit_method = "NONE"
    return o


def link_copy(src, name, loc, rot=(0, 0, 0), share_data=True):
    o = src.copy()
    if not share_data:
        o.data = src.data.copy()
    o.name = name
    o.location = loc
    o.rotation_euler = rot
    for c in src.users_collection:
        if o.name not in c.objects:  # copying a rigid body auto-links it to RigidBodyWorld
            c.objects.link(o)
    return o


def smooth(obj):
    for p in obj.data.polygons:
        p.use_smooth = True


# ------------------------------------------------------------------ rigid bodies
def collider(o, thickness=0.02, friction=5.0):
    o.modifiers.new("col", "COLLISION")
    o.collision.thickness_outer = thickness
    o.collision.cloth_friction = friction
    for name, val in (("damping_factor", 0.6), ("damping", 0.6), ("friction_factor", 0.6)):
        if hasattr(o.collision, name):
            setattr(o.collision, name, val)
    return o


def rb_world(frames, substeps=20, iterations=20):
    sc = bpy.context.scene
    if sc.rigidbody_world is None:
        bpy.ops.rigidbody.world_add()
    w = sc.rigidbody_world
    w.point_cache.frame_start = 1
    w.point_cache.frame_end = frames
    try:
        w.substeps_per_frame = substeps
    except Exception:
        w.steps_per_second = substeps * FPS
    w.solver_iterations = iterations
    if w.collection is None:
        w.collection = bpy.data.collections.new("RigidBodyWorld")
    return w


def rb_add(obj, kind="ACTIVE", shape="BOX", mass=1.0, friction=0.5, bounce=0.1, margin=0.001,
           damping=(0.04, 0.1)):
    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    bpy.ops.rigidbody.object_add(type=kind)
    rb = obj.rigid_body
    rb.collision_shape = shape
    rb.mass = mass
    rb.friction = friction
    rb.restitution = bounce
    rb.use_margin = True
    rb.collision_margin = margin
    rb.linear_damping, rb.angular_damping = damping
    return rb


def rb_clone(src, name, loc, rot=(0, 0, 0)):
    """Fast duplicate of a rigid body object (no operator per object)."""
    o = link_copy(src, name, loc, rot)
    rbc = bpy.context.scene.rigidbody_world.collection
    if o.name not in rbc.objects:
        rbc.objects.link(o)
    return o


# ------------------------------------------------------------------ sim stepping + sound events
class Tracker:
    """Steps the scene frame by frame (filling physics caches) and turns sudden
    velocity changes into audio events: impacts, squishes, clinks."""

    def __init__(self, objs, sound, fps=FPS, threshold=1.2, deform=False, pitch_by_size=True, max_per_frame=6):
        self.objs = list(objs)
        self.sound = sound
        self.fps = fps
        self.th = threshold
        self.deform = deform
        self.max_pf = max_per_frame
        self.prev = {}
        self.prev_v = {}
        self.events = []
        self.sizes = {o.name: max(o.dimensions) for o in self.objs}

    def _pos(self, o, dg):
        if self.deform:
            ev = o.evaluated_get(dg)
            me = ev.data
            n = len(me.vertices)
            if n == 0:
                return o.matrix_world.translation.copy()
            import numpy as np
            co = np.empty(n * 3)
            me.vertices.foreach_get("co", co)
            c = co.reshape(-1, 3).mean(0)
            return ev.matrix_world @ Vector(c)
        return o.matrix_world.translation.copy()

    def run(self, f0, f1, t_offset=0.0, record=None):
        """Step f0..f1. `record`: list of objects whose world transform is captured each
        frame (for baking to keyframes); returned in self.records."""
        sc = bpy.context.scene
        g = Vector(sc.gravity)
        dt = 1.0 / self.fps
        self.records = {o: [] for o in (record or [])}
        for f in range(f0, f1 + 1):
            sc.frame_set(f)
            dg = bpy.context.evaluated_depsgraph_get()
            for o in self.records:
                loc, rot, _ = o.matrix_world.decompose()
                self.records[o].append((tuple(loc), tuple(rot)))
            cands = []
            for o in self.objs:
                p = self._pos(o, dg)
                if o.name in self.prev:
                    v = (p - self.prev[o.name]) / dt
                    if o.name in self.prev_v:
                        dv = v - self.prev_v[o.name] - g * dt
                        mag = dv.length
                        if mag > self.th and self.prev_v[o.name].length > 0.3:
                            cands.append((mag, o, p))
                    self.prev_v[o.name] = v
                self.prev[o.name] = p
            cands.sort(key=lambda c: -c[0])
            t = t_offset + (f - 1) * dt
            for mag, o, p in cands[: self.max_pf]:
                inten = max(0.08, min(1.0, mag / 6.0))
                ev = {"t": round(t, 4), "kind": self.sound, "intensity": round(inten, 3),
                      "pan": round(max(-1, min(1, p.x / 2.5)), 3)}
                if self.sound in ("wood", "metal", "glass", "note") and self.sizes.get(o.name):
                    # smaller pieces ring higher
                    s = self.sizes[o.name]
                    base = {"wood": 300, "metal": 520, "glass": 2400, "note": 440}[self.sound]
                    ev["pitch"] = round(base * min(4.0, max(0.5, (0.25 / max(s, 0.02)) ** 0.5)), 1)
                self.events.append(ev)
        return self.events


def frame_change_handler(fn):
    bpy.app.handlers.frame_change_pre.clear()
    bpy.app.handlers.frame_change_pre.append(lambda scene, *a: fn(scene.frame_current))


def render_frames(out_dir, f0, f1):
    sc = bpy.context.scene
    sc.frame_start, sc.frame_end = f0, f1
    sc.render.filepath = f"{out_dir}/f_"
    bpy.ops.render.render(animation=True)


def burst(obj, frame, center, radius, mat, count=900, speed=3.2, drop_r=0.022, shard=False):
    """Payoff: at `frame` the object vanishes and bursts into droplets of the same
    material that fly out and land with real particle physics (they collide with
    every object that has a Collision modifier)."""
    sc = bpy.context.scene
    obj.hide_render = False
    obj.keyframe_insert("hide_render", frame=frame - 1)
    obj.hide_render = True
    obj.keyframe_insert("hide_render", frame=frame)
    obj.hide_viewport = False
    # droplet shape (kept far away; only its instances are seen)
    if shard:
        # irregular angular fragment
        bpy.ops.mesh.primitive_ico_sphere_add(radius=drop_r * 1.4, subdivisions=1, location=(0, 0, -60))
        drop = bpy.context.active_object
        drop.scale = (1.0, 0.55, 0.3)
    else:
        bpy.ops.mesh.primitive_ico_sphere_add(radius=drop_r, subdivisions=2, location=(0, 0, -60))
        drop = bpy.context.active_object
        smooth(drop)
    assign(drop, mat)
    # hidden emitter where the object is at the moment it bursts
    bpy.ops.mesh.primitive_ico_sphere_add(radius=radius, subdivisions=3, location=center)
    em = bpy.context.active_object
    em.show_instancer_for_render = False
    em.show_instancer_for_viewport = False
    mod = em.modifiers.new("burst", "PARTICLE_SYSTEM")
    ps = mod.particle_system.settings
    ps.count = count
    ps.frame_start = frame
    ps.frame_end = frame + 1
    ps.lifetime = 2000
    ps.emit_from = "VOLUME"
    ps.normal_factor = 0.0
    ps.object_align_factor = (0, 0, 0)
    ps.factor_random = speed
    ps.physics_type = "NEWTON"
    ps.mass = 0.02
    ps.particle_size = 1.0
    ps.size_random = 0.6
    ps.render_type = "OBJECT"
    ps.instance_object = drop
    ps.use_rotations = True
    ps.rotation_factor_random = 1.0
    try:
        ps.use_die_on_collision = False
        ps.effector_weights.gravity = 1.0
    except Exception:
        pass
    mod.particle_system.point_cache.frame_start = 1
    mod.particle_system.point_cache.frame_end = sc.frame_end
    return em


def burst_events(t, n=14, kind="squish"):
    """Pop/crack + the fragments landing (wet droplets or hard shards)."""
    import random
    r = random.Random(int(t * 1000))
    if kind == "shatter":
        ev = [{"t": round(t, 3), "kind": "crack", "intensity": 1.0, "gain": 1.1},
              {"t": round(t + 0.01, 3), "kind": "shatter", "intensity": 1.0, "gain": 1.0}]
        land = "glass"
    else:
        ev = [{"t": round(t, 3), "kind": "pop", "intensity": 1.0, "gain": 1.2},
              {"t": round(t + 0.01, 3), "kind": "squish", "intensity": 1.0, "gain": 1.0}]
        land = "squish"
    for k in range(n):
        ev.append({"t": round(t + 0.25 + r.random() * 0.7, 3), "kind": land, "intensity": 0.25 + r.random() * 0.25,
                   "gain": 0.4, "pan": r.uniform(-.6, .6)})
    return ev


def soft_shape(kind, size, loc):
    """Closed, evenly subdivided shapes that work as pressurised cloth or rigid bodies.
    size = overall diameter (m). Returns the new object."""
    import bmesh as _bm
    r = size / 2
    if kind == "sphere":
        bpy.ops.mesh.primitive_uv_sphere_add(radius=r, segments=40, ring_count=24, location=loc)
    elif kind == "capsule":
        bpy.ops.mesh.primitive_uv_sphere_add(radius=r * 0.75, segments=40, ring_count=24, location=loc)
        o = bpy.context.active_object
        bm = _bm.new(); bm.from_mesh(o.data)
        for v in bm.verts:
            v.co.z += r * 0.5 if v.co.z > 0 else -r * 0.5
        bm.to_mesh(o.data); bm.free()
    elif kind == "torus":
        bpy.ops.mesh.primitive_torus_add(major_radius=r * 0.66, minor_radius=r * 0.34, major_segments=48,
                                         minor_segments=20, location=loc)
    elif kind == "cylinder":
        bpy.ops.mesh.primitive_cylinder_add(radius=r, depth=size * 0.9, vertices=40, location=loc)
        o = bpy.context.active_object
        m = o.modifiers.new("sub", "SUBSURF"); m.levels = 2
        bpy.ops.object.modifier_apply(modifier="sub")
    else:  # rounded cube
        bpy.ops.mesh.primitive_cube_add(size=size, location=loc)
        o = bpy.context.active_object
        m = o.modifiers.new("sub", "SUBSURF"); m.levels = 3; m.subdivision_type = "SIMPLE"
        bpy.ops.object.modifier_apply(modifier="sub")
        c = o.modifiers.new("cast", "CAST"); c.factor = 0.25
        bpy.ops.object.modifier_apply(modifier="cast")
    o = bpy.context.active_object
    smooth(o)
    return o


# ------------------------------------------------------------------ bake-once support
def use_disk_caches():
    """Point every physics cache (cloth, soft body, particles) at disk so a baked shot
    can be saved and re-opened by any render job with identical results."""
    for o in bpy.context.scene.objects:
        for m in o.modifiers:
            pc = None
            if m.type in ("CLOTH", "SOFT_BODY"):
                pc = m.point_cache
            elif m.type == "PARTICLE_SYSTEM":
                pc = m.particle_system.point_cache
            if pc is not None:
                pc.use_disk_cache = True
                pc.use_library_path = False


def _fcurves(obj):
    act = obj.animation_data.action
    try:
        return act.fcurves
    except Exception:
        slot = obj.animation_data.action_slot
        return act.layers[0].strips[0].channelbag(slot).fcurves


def bake_transforms(records, f0):
    """records: {obj: [(loc, quat), ...]} per frame from f0. Replaces any animation with
    dense per-frame keys (location + quaternion, sign-continuous) and turns off the
    rigid body world so playback is identical everywhere."""
    for o, frames in records.items():
        if not frames:
            continue
        o.animation_data_clear()
        o.rotation_mode = "QUATERNION"
        loc0, q0 = frames[0]
        o.location = loc0
        o.rotation_quaternion = q0
        o.keyframe_insert("location", frame=f0)
        o.keyframe_insert("rotation_quaternion", frame=f0)
        n = len(frames)
        prev = None
        quats = []
        for (_, q) in frames:
            q = list(q)
            if prev is not None and sum(a * b for a, b in zip(prev, q)) < 0:
                q = [-x for x in q]
            quats.append(q)
            prev = q
        for fc in _fcurves(o):
            idx = fc.array_index
            if fc.data_path == "location":
                vals = [fr[0][idx] for fr in frames]
            elif fc.data_path == "rotation_quaternion":
                vals = [q[idx] for q in quats]
            else:
                continue
            fc.keyframe_points.clear()
            fc.keyframe_points.add(n)
            co = []
            for k in range(n):
                co += [f0 + k, vals[k]]
            fc.keyframe_points.foreach_set("co", co)
            fc.update()
    w = bpy.context.scene.rigidbody_world
    if w is not None:
        w.enabled = False


# ------------------------------------------------------------------ liquids (Mantaflow FLIP)
LIQUIDS = {
    # name: (colour, look, viscosity strength (None = water-thin))
    "water": ("#d4ecff", "water", None),
    "milk": ("#f4f1ea", "opaque", None),
    "oil": ("#e8b33c", "clear", 0.02),
    "honey": ("#d88a00", "clear", 0.025),
    "chocolate": ("#24120a", "choc", 0.01),
    "slime": ("#4fd11a", "slime", 0.04),
    "paint": ("#3d7bff", "opaque", 0.05),
    "lava": ("#ff5000", "lava", 0.05),
    "mercury": ("#d8dde3", "metal", None),
}


def liquid_render_setup():
    """Refractive liquids need real light paths: fast-GI cuts paths after a few bounces,
    which turns the inside of water black."""
    sc = bpy.context.scene
    try:
        sc.cycles.use_fast_gi = False
    except Exception:
        pass
    sc.cycles.max_bounces = 12
    sc.cycles.transmission_bounces = 12
    sc.cycles.transparent_max_bounces = 8
    sc.cycles.glossy_bounces = 4
    sc.cycles.volume_bounces = 1


def _refractive(name, tint, absorb, density, ior, rough=0.0, coat=0.0):
    """Clear liquid: glass BSDF + coloured volume absorption; shadow rays pass through
    (no caustics on CPU, so this keeps shadows light like real water's)."""
    m = bpy.data.materials.new(f"liq_{name}")
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    b = nt.nodes.new("ShaderNodeBsdfPrincipled")
    _inp(b, "Base Color", hex_rgba(tint))
    _inp(b, ["Transmission Weight", "Transmission"], 1.0)
    _inp(b, "IOR", ior)
    _inp(b, "Roughness", rough)
    if coat:
        _inp(b, ["Coat Weight", "Clearcoat"], coat)
    tr = nt.nodes.new("ShaderNodeBsdfTransparent")
    _inp(tr, "Color", hex_rgba(tint))
    lp = nt.nodes.new("ShaderNodeLightPath")
    mix = nt.nodes.new("ShaderNodeMixShader")
    nt.links.new(lp.outputs["Is Shadow Ray"], mix.inputs[0])
    nt.links.new(b.outputs[0], mix.inputs[1])
    nt.links.new(tr.outputs[0], mix.inputs[2])
    nt.links.new(mix.outputs[0], out.inputs["Surface"])
    if density > 0:
        va = nt.nodes.new("ShaderNodeVolumeAbsorption")
        _inp(va, "Color", hex_rgba(absorb))
        _inp(va, "Density", density)
        nt.links.new(va.outputs[0], out.inputs["Volume"])
    return m


def lava_material(name="lava"):
    """Molten rock: dark cooling crust with glowing cracks (noise -> ramp -> emission)."""
    try:
        bpy.context.scene.view_settings.look = "AgX - Punchy"     # keeps the glow orange, not peach
    except Exception:
        pass
    m = bpy.data.materials.new(f"liq_{name}")
    m.use_nodes = True
    nt = m.node_tree
    b = nt.nodes.get("Principled BSDF")
    _inp(b, "Roughness", 0.55)
    tc = nt.nodes.new("ShaderNodeTexCoord")
    nz = nt.nodes.new("ShaderNodeTexNoise")
    _inp(nz, "Scale", 4.5)
    _inp(nz, "Detail", 8.0)
    _inp(nz, "Roughness", 0.62)
    _inp(nz, "Distortion", 0.6)
    nt.links.new(tc.outputs["Object"], nz.inputs["Vector"])
    hot = nt.nodes.new("ShaderNodeValToRGB")          # emission colour (black = crust)
    e = hot.color_ramp.elements
    e[0].position, e[0].color = 0.47, (0.0, 0.0, 0.0, 1)
    e[1].position, e[1].color = 0.60, (1.0, 0.30, 0.01, 1)
    e3 = hot.color_ramp.elements.new(0.74)
    e3.color = (1.0, 0.62, 0.12, 1)
    nt.links.new(nz.outputs["Fac"], hot.inputs["Fac"])
    crust = nt.nodes.new("ShaderNodeValToRGB")        # base colour: charcoal crust -> red-hot
    c = crust.color_ramp.elements
    c[0].position, c[0].color = 0.47, (0.018, 0.008, 0.005, 1)
    c[1].position, c[1].color = 0.62, (0.45, 0.12, 0.0, 1)
    nt.links.new(nz.outputs["Fac"], crust.inputs["Fac"])
    nt.links.new(crust.outputs["Color"], b.inputs["Base Color"])
    nt.links.new(hot.outputs["Color"], b.inputs["Emission Color"] if "Emission Color" in b.inputs else b.inputs["Emission"])
    _inp(b, "Emission Strength", 3.0)
    return m


def dim_studio(factor=0.15):
    """Lights down: an emissive subject (lava) only reads as glowing in a dark room."""
    for o in bpy.context.scene.objects:
        if o.type == "LIGHT":
            o.data.energy *= factor
    w = bpy.context.scene.world
    if w and w.use_nodes:
        bg = w.node_tree.nodes.get("Background")
        if bg:
            bg.inputs["Strength"].default_value *= factor


def burn_material(name, base_hex, start, length=45):
    """Surface that chars from `base_hex` to charcoal with glowing embers, starting at frame
    `start` (keyframed, so it renders identically in every chunk)."""
    m = material(name, base_hex, "plastic", rough=.45, vivid=False)
    nt = m.node_tree
    b = nt.nodes.get("Principled BSDF")
    k = nt.nodes.new("ShaderNodeValue")
    k.outputs[0].default_value = 0.0
    k.outputs[0].keyframe_insert("default_value", frame=start)
    k.outputs[0].default_value = 1.0
    k.outputs[0].keyframe_insert("default_value", frame=start + length)
    mixc = nt.nodes.new("ShaderNodeMix")
    mixc.data_type = "RGBA"
    nt.links.new(k.outputs[0], mixc.inputs["Factor"])
    mixc.inputs["A"].default_value = hex_rgba(base_hex)
    mixc.inputs["B"].default_value = (0.02, 0.016, 0.014, 1)
    nt.links.new(mixc.outputs["Result"], b.inputs["Base Color"])
    rough = nt.nodes.new("ShaderNodeMapRange")
    nt.links.new(k.outputs[0], rough.inputs["Value"])
    rough.inputs["To Min"].default_value = 0.45
    rough.inputs["To Max"].default_value = 0.9
    nt.links.new(rough.outputs[0], b.inputs["Roughness"])
    tc = nt.nodes.new("ShaderNodeTexCoord")
    nz = nt.nodes.new("ShaderNodeTexNoise")
    _inp(nz, "Scale", 14.0)
    _inp(nz, "Detail", 6.0)
    nt.links.new(tc.outputs["Object"], nz.inputs["Vector"])
    emb = nt.nodes.new("ShaderNodeValToRGB")
    e = emb.color_ramp.elements
    e[0].position, e[0].color = 0.56, (0, 0, 0, 1)
    e[1].position, e[1].color = 0.68, (1.0, 0.25, 0.02, 1)
    nt.links.new(nz.outputs["Fac"], emb.inputs["Fac"])
    nt.links.new(emb.outputs["Color"], b.inputs["Emission Color"] if "Emission Color" in b.inputs else b.inputs["Emission"])
    st = nt.nodes.new("ShaderNodeMath")
    st.operation = "MULTIPLY"
    st.inputs[1].default_value = 5.0
    nt.links.new(k.outputs[0], st.inputs[0])
    nt.links.new(st.outputs[0], b.inputs["Emission Strength"])
    return m


def embers(obj, start, end, count=260):
    """Glowing sparks rising off a burning object (particle system, cached with the shot)."""
    bpy.ops.mesh.primitive_ico_sphere_add(radius=0.006, subdivisions=1, location=(0, 0, -20))
    sp = bpy.context.active_object
    sp.name = "ember"
    sp.hide_render = False
    m = material("ember", "#ff7a1a", "emission", vivid=False)
    _inp(m.node_tree.nodes.get("Principled BSDF"), "Emission Strength", 18.0)
    assign(sp, m)
    ps_mod = obj.modifiers.new("embers", "PARTICLE_SYSTEM")
    ps = ps_mod.particle_system.settings
    ps.count = count
    ps.frame_start, ps.frame_end = start, end
    ps.lifetime = 34
    ps.lifetime_random = 0.6
    ps.emit_from = "FACE"
    ps.normal_factor = 0.25
    ps.factor_random = 0.25
    ps.effector_weights.gravity = -0.12
    ps.render_type = "OBJECT"
    ps.instance_object = sp
    ps.particle_size = 1.0
    ps.size_random = 0.6
    ps.use_dead = False
    obj.show_instancer_for_render = True
    return sp


def liquid_material(name):
    col, look, _ = LIQUIDS[name]
    liquid_render_setup()
    if look == "water":
        return _refractive(name, "#f2f9ff", "#3f86c8", 0.6, 1.333)
    if look == "clear":
        return _refractive(name, col, col, 6.0, 1.45, coat=0.2)
    if look == "slime":
        return _refractive(name, "#c9ff9e", col, 9.0, 1.40, rough=0.06, coat=0.5)
    if look == "metal":
        return material(f"liq_{name}", col, "metal", rough=0.05)
    if look == "lava":
        return lava_material(name)
    if look == "choc":
        m = material(f"liq_{name}", col, "glossy", rough=0.22, vivid=False)
        _inp(m.node_tree.nodes.get("Principled BSDF"), ["Coat Weight", "Clearcoat"], 0.35)
        return m
    return material(f"liq_{name}", col, "glossy", rough=0.12, vivid=False)


def fluid_domain(size, loc, frames, res=80, viscosity=None, mesh_scale=1, open_borders=True):
    bpy.ops.mesh.primitive_cube_add(size=1, location=loc)
    d = bpy.context.active_object
    d.name = "fluid_domain"
    d.scale = size
    bpy.ops.object.transform_apply(scale=True)
    mod = d.modifiers.new("fluid", "FLUID")
    mod.fluid_type = "DOMAIN"
    ds = mod.domain_settings
    ds.domain_type = "LIQUID"
    ds.resolution_max = res
    ds.use_mesh = True
    ds.cache_type = "ALL"
    ds.cache_frame_start = 1
    ds.cache_frame_end = frames
    ds.cache_directory = "//fluid_cache"
    # (tested: fractional obstacles + smaller mesh particle radius leak through thin effectors
    # and make a crumpled surface, so they stay off; extra smoothing calms flicker instead)
    for k, v in (("mesh_scale", mesh_scale), ("mesh_smoothen_pos", 3), ("mesh_smoothen_neg", 3),
                 ("use_adaptive_timesteps", True), ("cfl_condition", 1.5), ("timesteps_max", 8), ("timesteps_min", 2)):
        if hasattr(ds, k):
            try:
                setattr(ds, k, v)
            except Exception:
                pass
    for side in ("front", "back", "left", "right", "top"):
        if hasattr(ds, f"use_collision_border_{side}"):
            # open: liquid leaving the domain just disappears; closed: it pools against
            # the (off-camera) domain walls. The top always stays open.
            setattr(ds, f"use_collision_border_{side}", (not open_borders) and side != "top")
    if viscosity:
        if hasattr(ds, "use_viscosity"):
            ds.use_viscosity = True
            if hasattr(ds, "viscosity_value"):
                ds.viscosity_value = viscosity
    for p in d.data.polygons:
        p.use_smooth = True
    return d


def fluid_flow(obj, behavior="GEOMETRY", velocity=(0, 0, 0)):
    mod = obj.modifiers.new("fluid", "FLUID")
    mod.fluid_type = "FLOW"
    fs = mod.flow_settings
    fs.flow_type = "LIQUID"
    fs.flow_behavior = behavior
    fs.flow_source = "MESH"
    if any(velocity):
        fs.use_initial_velocity = True
        fs.velocity_coord = velocity
    obj.hide_render = True
    obj.display_type = "WIRE"
    return mod


def fluid_effector(obj):
    mod = obj.modifiers.new("fluid", "FLUID")
    mod.fluid_type = "EFFECTOR"
    mod.effector_settings.effector_type = "COLLISION"
    if hasattr(mod.effector_settings, "surface_distance"):
        mod.effector_settings.surface_distance = 0.0
    return mod


def bake_fluids():
    for d in [o for o in bpy.context.scene.objects if any(m.type == "FLUID" and m.fluid_type == "DOMAIN" for m in o.modifiers)]:
        bpy.context.view_layer.objects.active = d
        d.select_set(True)
        with bpy.context.temp_override(active_object=d, object=d, selected_objects=[d]):
            bpy.ops.fluid.bake_all()


def glass_material(name="glass", tint="#f3fbf7", edge="#5fb894", density=22.0, rough=0.0, ior=1.52):
    """Physically based float glass: refraction (IOR 1.52), clear faces and the green tint
    real soda-lime glass shows along its edges (volume absorption over the edge length)."""
    liquid_render_setup()
    return _refractive(name, _vivid_hex(tint), edge, density, ior, rough=rough)


def _vivid_hex(h):
    """Coloured glass (tinted marbles) gets full saturation too, but keeps its brightness so the
    glass stays see-through (only 15 % darker). Clear and pale tints (s < 0.22) are unchanged."""
    if not isinstance(h, str):
        return h
    r, g, b = [int(h.lstrip("#")[i: i + 2], 16) / 255 for i in (0, 2, 4)]
    hh, ss, vv = colorsys.rgb_to_hsv(r, g, b)
    if ss < 0.22 or vv < 0.3:
        return h
    r, g, b = colorsys.hsv_to_rgb(hh, 1 - (1 - ss) * VIVID_SAT, vv * 0.85)
    return "#%02x%02x%02x" % (int(round(r * 255)), int(round(g * 255)), int(round(b * 255)))


def shatter_pane(name, X, width, height, z0, thick, impact, mat, seed=0, density=2500,
                 bond=0.4, hold=0.6, shrink=0.0012):
    """A pane in the plane x = X (y in [-w/2, w/2], z in [z0, z0 + h]) pre-cut into a real
    impact pattern (radial + concentric cracks around `impact` = (y, z - z0)). Shards are
    glued to their neighbours and the frame by breakable FIXED constraints, so a hit breaks
    it locally and the cracks run outward the way glass does. Returns shards sorted by
    distance to the impact."""
    from simlab.common import fracture as F
    cells = F.radial_shards(width, height, impact, random.Random(seed))
    objs = []
    for ci, c in enumerate(cells):
        cy, cz = F.centroid(c["poly"])
        poly = []
        for (py, pz) in c["poly"]:                  # pull each shard in a hair: no start overlaps
            dy, dz = py - cy, pz - cz
            d = math.hypot(dy, dz) or 1.0
            k = max(0.0, d - shrink) / d
            poly.append((dy * k, dz * k))
        n = len(poly)
        verts = [(-thick / 2, y, z) for (y, z) in poly] + [(thick / 2, y, z) for (y, z) in poly]
        faces = [tuple(range(n))[::-1], tuple(range(n, 2 * n))]
        faces += [(i, (i + 1) % n, n + (i + 1) % n, n + i) for i in range(n)]
        me = bpy.data.meshes.new(f"{name}{ci}")
        me.from_pydata(verts, [], faces)
        bm = bmesh.new()
        bm.from_mesh(me)
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        bm.to_mesh(me)
        bm.free()
        o = bpy.data.objects.new(f"{name}{ci}", me)
        o.location = (X, cy, z0 + cz)
        bpy.context.scene.collection.objects.link(o)
        assign(o, mat)
        area = F.area(c["poly"])
        rb_add(o, "ACTIVE", "CONVEX_HULL", mass=max(0.004, density * area * thick), friction=.4, bounce=.15,
               margin=0.0004)
        objs.append(o)
    # frame anchor (hidden) + bonds
    anchor = box(f"{name}_anchor", (0.02, width + 0.1, height + 0.1), (X + thick + 0.03, 0, z0 + height / 2))
    anchor.hide_render = True
    rb_add(anchor, "PASSIVE", "BOX")
    anchor.rigid_body.collision_collections[0] = False
    anchor.rigid_body.collision_collections[19] = True

    def bond_between(a, b, at, thr):
        e = bpy.data.objects.new(f"{name}_bond", None)
        e.location = at
        bpy.context.scene.collection.objects.link(e)
        bpy.ops.object.select_all(action="DESELECT")
        bpy.context.view_layer.objects.active = e
        e.select_set(True)
        bpy.ops.rigidbody.constraint_add(type="FIXED")
        rc = e.rigid_body_constraint
        rc.object1, rc.object2 = a, b
        rc.use_breaking = True
        rc.breaking_threshold = thr
        rc.disable_collisions = True

    for a, c in enumerate(cells):
        for b, (my, mz) in c["nbrs"].items():
            if b > a:
                bond_between(objs[a], objs[b], (X, my, z0 + mz), bond)
        if c["border"]:
            cy, cz = F.centroid(c["poly"])
            bond_between(objs[a], anchor, (X, cy, z0 + cz), hold)
    iy, iz = impact
    objs.sort(key=lambda o: (o.location.y - iy) ** 2 + (o.location.z - z0 - iz) ** 2)
    # the uncut pane that is actually seen until the first crack (pre-cut seams would show)
    intact = box(f"{name}_intact", (thick, width, height), (X, 0, z0 + height / 2))
    assign(intact, mat)
    return objs, intact


def swap_on_break(intact, shards, records, f0, step=0.0015):
    """After baking: show `intact` until the impact, then the shards. The impact is the first
    frame a shard jumps more than `step` in one frame (slow settling of the bonded pane under
    gravity stays far below that)."""
    tracks = [records[o] for o in shards if o in records and len(records[o]) > 1]
    n = max((len(v) for v in tracks), default=0)
    brk = None
    for i in range(1, n):
        for tr in tracks:
            if i >= len(tr):
                continue
            p, q = tr[i - 1][0], tr[i][0]
            if (p[0] - q[0]) ** 2 + (p[1] - q[1]) ** 2 + (p[2] - q[2]) ** 2 > step * step:
                brk = f0 + i - 1
                break
        if brk is not None:
            break
    if brk is None:                                   # never cracked: the pane stays whole
        for o in shards:
            o.hide_render = True
        return "intact"
    for o in shards:
        o.hide_render = True
        o.keyframe_insert("hide_render", frame=brk - 1)
        o.hide_render = False
        o.keyframe_insert("hide_render", frame=brk)
    intact.hide_render = False
    intact.keyframe_insert("hide_render", frame=brk - 1)
    intact.hide_render = True
    intact.keyframe_insert("hide_render", frame=brk)
    return f"break@{brk}"


def wood_material(name, light="#d9b48a", dark="#9c6b43", scale=3.0, rough=0.42, rot=0.0):
    """Procedural wood grain (stretched noise rings) with a light clear-coat."""
    m = material(name, light, "plastic", rough=rough, vivid=False)
    nt = m.node_tree
    b = nt.nodes.get("Principled BSDF")
    tc = nt.nodes.new("ShaderNodeTexCoord")
    mp = nt.nodes.new("ShaderNodeMapping")
    mp.inputs["Scale"].default_value = (scale * 4.0, scale * 0.25, scale * 4.0)
    mp.inputs["Rotation"].default_value = (0, 0, rot)
    nt.links.new(tc.outputs["Object"], mp.inputs["Vector"])
    # long fibres: noise stretched hard along the grain, plus soft growth rings across it
    wv = nt.nodes.new("ShaderNodeTexNoise")
    wv.inputs["Scale"].default_value = 3.0
    wv.inputs["Detail"].default_value = 3.0
    wv.inputs["Roughness"].default_value = 0.55
    wv.inputs["Distortion"].default_value = 0.4
    nt.links.new(mp.outputs["Vector"], wv.inputs["Vector"])
    rp = nt.nodes.new("ShaderNodeValToRGB")
    rp.color_ramp.elements[0].color = hex_rgba(dark)
    rp.color_ramp.elements[1].color = hex_rgba(light)
    rp.color_ramp.elements[0].position = 0.35
    rp.color_ramp.elements[1].position = 0.65
    nt.links.new(wv.outputs["Fac"], rp.inputs["Fac"])
    nt.links.new(rp.outputs["Color"], b.inputs["Base Color"])
    _inp(b, ["Coat Weight", "Clearcoat"], 0.25)
    return m


def prism(name, outline, z0, height, bevel=0.006, loc=(0, 0, 0)):
    """Extrude a 2D outline polygon [(x, y), ...] (CCW) from z0 to z0+height, bevelled edges."""
    n = len(outline)
    verts = [(x, y, z0) for x, y in outline] + [(x, y, z0 + height) for x, y in outline]
    faces = [tuple(range(n))[::-1], tuple(range(n, 2 * n))]
    faces += [(i, (i + 1) % n, n + (i + 1) % n, n + i) for i in range(n)]
    me = bpy.data.meshes.new(name)
    me.from_pydata(verts, [], faces)
    bm = bmesh.new()
    bm.from_mesh(me)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(me)
    bm.free()
    o = bpy.data.objects.new(name, me)
    o.location = loc
    bpy.context.scene.collection.objects.link(o)
    if bevel:
        bv = o.modifiers.new("bev", "BEVEL")
        bv.width = bevel
        bv.segments = 3
        bv.limit_method = "ANGLE"
        wn = o.modifiers.new("wn", "WEIGHTED_NORMAL")
        wn.keep_sharp = True
    return o


def stone_material(name, base="#f1efe9", vein="#6b6863", kind="marble", scale=2.5, rough=0.18, tint_by_object=False,
                   vein_width=0.035, detail=12.0, distortion=1.8):
    """Polished stone with object-space texture (copies of one mesh share the same pattern).
    kind: marble (soft distorted veins), terrazzo/terracotta (speckled clay), slate (fine grain).
    tint_by_object: multiply the colour by the object's colour (for per-object colour drifts)."""
    m = material(name, base, "stone", rough=rough, vivid=False)
    nt = m.node_tree
    b = nt.nodes.get("Principled BSDF")
    tc = nt.nodes.new("ShaderNodeTexCoord")
    mp = nt.nodes.new("ShaderNodeMapping")
    mp.inputs["Scale"].default_value = (scale, scale, scale)
    nt.links.new(tc.outputs["Object"], mp.inputs["Vector"])
    rp = nt.nodes.new("ShaderNodeValToRGB")
    if kind == "marble":
        # thin veins where a distorted noise crosses 0.5, plus a soft cloudy layer
        ns = nt.nodes.new("ShaderNodeTexNoise")
        ns.inputs["Scale"].default_value = 1.3
        ns.inputs["Detail"].default_value = detail
        ns.inputs["Roughness"].default_value = 0.62
        ns.inputs["Distortion"].default_value = distortion
        nt.links.new(mp.outputs["Vector"], ns.inputs["Vector"])
        sub = nt.nodes.new("ShaderNodeMath")
        sub.operation = "SUBTRACT"
        sub.inputs[1].default_value = 0.5
        nt.links.new(ns.outputs["Fac"], sub.inputs[0])
        ab = nt.nodes.new("ShaderNodeMath")
        ab.operation = "ABSOLUTE"
        nt.links.new(sub.outputs[0], ab.inputs[0])
        rp.color_ramp.elements[0].position = 0.0
        rp.color_ramp.elements[0].color = hex_rgba(vein)
        rp.color_ramp.elements[1].position = vein_width
        rp.color_ramp.elements[1].color = hex_rgba(base)
        nt.links.new(ab.outputs[0], rp.inputs["Fac"])
        cloud = nt.nodes.new("ShaderNodeTexNoise")
        cloud.inputs["Scale"].default_value = 0.8
        cloud.inputs["Detail"].default_value = 4.0
        nt.links.new(mp.outputs["Vector"], cloud.inputs["Vector"])
        soft = nt.nodes.new("ShaderNodeMix")
        soft.data_type = "RGBA"
        soft.blend_type = "MULTIPLY"
        nt.links.new(cloud.outputs["Fac"], soft.inputs["Factor"])
        soft.inputs["Factor"].default_value = 0.25
        nt.links.new(rp.outputs["Color"], soft.inputs[6])
        soft.inputs[7].default_value = (0.86, 0.85, 0.83, 1.0)
        rp_out = soft.outputs[2]
    else:
        ns = nt.nodes.new("ShaderNodeTexNoise")
        ns.inputs["Scale"].default_value = 40.0 if kind == "terracotta" else 18.0
        ns.inputs["Detail"].default_value = 10.0
        ns.inputs["Roughness"].default_value = 0.7
        nt.links.new(mp.outputs["Vector"], ns.inputs["Vector"])
        rp.color_ramp.elements[0].position = 0.45
        rp.color_ramp.elements[0].color = hex_rgba(vein)
        rp.color_ramp.elements[1].position = 0.6
        rp.color_ramp.elements[1].color = hex_rgba(base)
        nt.links.new(ns.outputs["Fac"], rp.inputs["Fac"])
        bump = nt.nodes.new("ShaderNodeBump")
        bump.inputs["Strength"].default_value = 0.12
        nt.links.new(ns.outputs["Fac"], bump.inputs["Height"])
        nt.links.new(bump.outputs["Normal"], b.inputs["Normal"])
    out = rp_out if kind == "marble" else rp.outputs["Color"]
    if tint_by_object:
        info = nt.nodes.new("ShaderNodeObjectInfo")
        mul = nt.nodes.new("ShaderNodeMix")
        mul.data_type = "RGBA"
        mul.blend_type = "MULTIPLY"
        mul.inputs["Factor"].default_value = 1.0
        nt.links.new(out, mul.inputs[6])
        nt.links.new(info.outputs["Color"], mul.inputs[7])
        out = mul.outputs[2]
    nt.links.new(out, b.inputs["Base Color"])
    return m
