"""Marble xylophone: a steel ball drops through a floating tower of metal bars and every bounce
rings the next note of a public-domain tune. Bars sit exactly where the ballistic arc (real g)
reaches them on the beat, angled along the impulse that sends the ball to the next bar; each one
lights up as it is struck. The repeat plays faster; the finale pulls back to the whole glowing
tower. Hook: "Guess the song"."""
import math

from simlab.common import bounce_plan as bp

NAME = "marble_xylophone"
DIRECT = True
FPS = 30
S = 9.81 / bp.G               # metres per planner pixel (so gravity is exactly 9.81 m/s^2)
R_BALL = 0.045
BAR_T = 0.024


def sample_params(rng):
    return {"song": str(rng.choice(sorted(bp.SONGS))), "bar_len": float(rng.uniform(96, 112)), "drift": float(rng.uniform(160, 220)),
            "plan_seed": int(rng.integers(1 << 30)), "hue0": float(rng.random()), "timbre": str(rng.choice(["bell", "glass"])),
            "bg": str(rng.choice(["#0e0f14", "#121118", "#0b0d12"])), "ball": str(rng.choice(["chrome", "gold", "glass"]))}


_cache = {}


def _plan(P):
    key = (P["song"], P["bar_len"], P["drift"], P["plan_seed"])
    if key not in _cache:
        _cache[key] = bp.plan(P)
    return _cache[key]


def plan(P):
    hits, pts, vout, bars, t_end = _plan(P)
    T = hits[-1][0] + 0.6 + 3.2
    return [{"frames": int(T * FPS), "label": "", "sub": "", "single": True}]


def quality(P):
    hits = _plan(P)[0]
    return 14 < hits[-1][0] < 50


def facts(P):
    name, comp, bpm, _ = bp.SONGS[P["song"]]
    return {"song": name, "composer": comp, "notes": len(_plan(P)[0]), "topic": "marble music"}


def hud(P, shot, t):
    name, comp, bpm, _ = bp.SONGS[P["song"]]
    hits = _plan(P)[0]
    if t < hits[-1][0] + 0.5:
        return [("Every bounce is a note", 200, 68), ("Guess the song?", 300, 50)]
    return [(name, 200, 64 if len(name) < 22 else 48), (comp, 290, 46)]


def ball_at(P, t):
    hits, pts, vout, bars, _ = _plan(P)
    import bisect
    ht = [h[0] for h in hits]
    k = bisect.bisect_right(ht, t) - 1
    if k < 0:
        x, y = 540.0, 0.5 * bp.G * t * t
    else:
        dt = t - ht[k]
        x = pts[k][0] + vout[k][0] * dt
        y = pts[k][1] + vout[k][1] * dt + 0.5 * bp.G * dt * dt
    return (x - 540) * S, -y * S


def build(P, shot, quality):
    """A tone-bar music machine on a walnut wall: anodised metal bars on chrome pegs, a steel ball,
    lights that travel with the camera (so the whole descent stays lit) and a follow-cam that
    tracks the ball in x and z, then pulls back to reveal the full machine."""
    import bpy
    import colorsys
    from simlab.three_d import bl
    hits, pts, vout, bars, _ = _plan(P)
    F = shot["frames"]
    bl.reset(frames=F, samples=32, quality=quality)
    bpy.context.scene.render.use_motion_blur = True
    bl.studio(P["bg"], light="soft", world_strength=0.22, size=200, back_y=60)
    ms = [m for _, m in hits]
    lo, hi = min(ms), max(ms)
    rb = R_BALL / S + BAR_T / S / 2                   # px: ball centre to bar centre
    xs = [(p[0] - 540) * S for p in pts]
    zs = [-p[1] * S for p in pts]
    # the studio floor sits at z = 0, right where the ball starts, and the machine runs far below it:
    # sink it out of the way so nothing cuts through the ball or the camera at the start
    cyc = bpy.data.objects.get("cyclorama")
    if cyc is not None:
        cyc.location.z = min(zs) - 6.0
    # walnut wall behind the machine
    # big enough that no camera framing (start close-up or the final pull-back) ever sees past its edge
    span_z = max(zs) - min(zs)
    mx_ = max(30.0, 0.45 * span_z)
    wall = bl.box("wall", (max(xs) - min(xs) + 2 * mx_, 0.05, span_z + 60),
                  ((max(xs) + min(xs)) / 2, 0.24, (max(zs) + min(zs)) / 2))
    bl.assign(wall, bl.material("wallm", "#1c1e25", "plastic", rough=.7))
    peg_m = bl.textured("peg", "chrome")
    for i, (bc, ang, m) in enumerate(bars):
        p = pts[i]
        nx, ny = math.sin(ang), -math.cos(ang)
        cx, cy = p[0] - nx * rb, p[1] - ny * rb
        X, Z = (cx - 540) * S, -cy * S
        h = (P["hue0"] + (m - lo) / max(1, hi - lo) * 0.75) % 1
        r, g, b = colorsys.hsv_to_rgb(h, .7, .95)
        mat = bl.material(f"bar{i}", (r, g, b, 1), "metal", rough=0.18)
        bsdf = mat.node_tree.nodes.get("Principled BSDF")
        try:
            bsdf.inputs["Coat Weight"].default_value = 0.6
        except Exception:
            pass
        bsdf.inputs["Emission Color"].default_value = (r, g, b, 1)
        em = bsdf.inputs["Emission Strength"]
        f_hit = hits[i][0] * FPS + 1
        for (f, v) in ((1, 0.0), (f_hit - 1, 0.0), (f_hit, 6.0), (f_hit + 8, 1.3)):     # struck bars stay lit
            em.default_value = v
            em.keyframe_insert("default_value", frame=max(1, int(round(f))))
        L = P["bar_len"] * S
        o = bl.box(f"bar{i}", (L, 0.075, BAR_T), (X, 0, Z), bevel=0.008)
        o.rotation_euler = (0, ang, 0)
        bl.assign(o, mat)
        for u in (-0.36, 0.36):                       # two pegs into the wall
            px, pz = X + math.cos(ang) * L * u, Z - math.sin(ang) * L * u
            bpy.ops.mesh.primitive_cylinder_add(radius=0.007, depth=0.21, location=(px, 0.135, pz), rotation=(math.pi / 2, 0, 0))
            bl.assign(bpy.context.active_object, peg_m)
    bpy.ops.mesh.primitive_uv_sphere_add(radius=R_BALL, segments=48, ring_count=24, location=(0, 0, 0))
    ball = bpy.context.active_object
    bl.smooth(ball)
    bl.assign(ball, bl.material("ballm", "#f4f4f6", "glossy", rough=.08))
    t_last = hits[-1][0]
    cam = bl.camera((0, -2.6, 0), (0, 0, 0), lens=40)
    # lights ride with the camera so the deep end of the machine is as well lit as the top
    for name, energy, size, loc in (("key", 420.0, 1.6, (-1.1, 0.9, 0.4)), ("fill", 140.0, 2.0, (1.3, -0.2, 0.3))):
        ld = bpy.data.lights.new(name, "AREA")
        ld.energy, ld.size = energy, size
        lo_ = bpy.data.objects.new(name, ld)
        bpy.context.scene.collection.objects.link(lo_)
        lo_.parent = cam
        lo_.location = loc
        try:
            lo_.visible_camera = False                        # light, not a white card in shot
        except Exception:
            pass
    sc = bpy.context.scene

    def place(scene, *a):
        t = max(0.0, (scene.frame_current + scene.frame_subframe - 1) / FPS)
        x, z = ball_at(P, min(t, t_last + 0.5))
        ball.location = (x, 0, z)
    bpy.app.handlers.frame_change_pre.clear()
    bpy.app.handlers.frame_change_pre.append(place)
    # follow cam: critically-damped smoothing of the ball path in x and z, keyed every 3 frames
    f_end = int((t_last + 0.6) * FPS)
    x0, z0 = ball_at(P, 0.0)
    xc, zc = x0, z0 - 0.2
    vx = vz = 0.0
    k = 9.0
    dt = 1 / FPS
    for f in range(1, f_end + 1):
        x, z = ball_at(P, (f - 1) / FPS)
        ax = k * k * (x - xc) - 2 * k * vx
        az = k * k * (z - 0.15 - zc) - 2 * k * vz
        vx += ax * dt
        vz += az * dt
        xc += vx * dt
        zc += vz * dt
        if f == 1 or f % 3 == 0:
            bl.key_cam(cam, f, (xc + 0.18, -2.6, zc + 0.35), (xc, 0, zc - 0.05))
    zmid = (max(zs) + min(zs)) / 2
    xmid = (max(xs) + min(xs)) / 2
    span = max(max(zs) - min(zs) + 1.0, (max(xs) - min(xs) + 1.0) * 16 / 9)
    d = span / (2 * math.tan(math.atan(18 / 40))) * 1.05
    bl.key_cam(cam, f_end + 40, (xmid + 0.5, -d, zmid + 0.3), (xmid, 0, zmid))
    bl.key_cam(cam, F, (xmid + 0.55, -d * 1.03, zmid + 0.3), (xmid, 0, zmid))
    cam.data.clip_end = max(200.0, d * 3)
    place(sc)
    events = [{"t": float(t), "kind": "note", "timbre": P["timbre"], "intensity": .85, "pitch": bp.midi_hz(m)} for (t, m) in hits]
    events += [{"t": float(t) + .002, "kind": "metal", "intensity": .12, "pitch": bp.midi_hz(m) * 2} for (t, m) in hits]
    return {"track": [], "events": events}
