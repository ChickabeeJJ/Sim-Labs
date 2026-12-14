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
    import bpy
    import colorsys
    from simlab.three_d import bl
    hits, pts, vout, bars, _ = _plan(P)
    F = shot["frames"]
    bl.reset(frames=F, samples=28, quality=quality)
    bpy.context.scene.render.use_motion_blur = True
    # dark void: big dim world, no visible floor in frame (the tower floats)
    bl.studio(P["bg"], light="dramatic", world_strength=0.15, size=200, back_y=60)
    ms = [m for _, m in hits]
    lo, hi = min(ms), max(ms)
    rb = R_BALL / S + BAR_T / S / 2                   # px: ball centre to bar centre
    for i, (bc, ang, m) in enumerate(bars):
        p = pts[i]
        nx, ny = math.sin(ang), -math.cos(ang)
        cx, cy = p[0] - nx * rb, p[1] - ny * rb
        h = (P["hue0"] + (m - lo) / max(1, hi - lo) * 0.75) % 1
        r, g, b = colorsys.hsv_to_rgb(h, .65, .95)
        mat = bl.material(f"bar{i}", (r, g, b, 1), "metal", rough=0.25)
        bsdf = mat.node_tree.nodes.get("Principled BSDF")
        bsdf.inputs["Emission Color"].default_value = (r, g, b, 1)
        em = bsdf.inputs["Emission Strength"]
        f_hit = hits[i][0] * FPS + 1
        for (f, v) in ((1, 0.0), (f_hit - 1, 0.0), (f_hit, 9.0), (f_hit + 6, 1.2)):
            em.default_value = v
            em.keyframe_insert("default_value", frame=max(1, int(round(f))))
        o = bl.box(f"bar{i}", (P["bar_len"] * S, 0.07, BAR_T), ((cx - 540) * S, 0, -cy * S), bevel=0.006)
        o.rotation_euler = (0, ang, 0)
        bl.assign(o, mat)
    bpy.ops.mesh.primitive_uv_sphere_add(radius=R_BALL, segments=48, ring_count=24, location=(0, 0, 0))
    ball = bpy.context.active_object
    bl.smooth(ball)
    bl.assign(ball, bl.textured("ballm", "gold") if P["ball"] == "gold" else
              (bl.glass_material("ballg", tint="#eaf6ff", edge="#7fb0ff", density=6.0) if P["ball"] == "glass" else bl.textured("ballm", "chrome")))
    t_last = hits[-1][0]
    cam = bl.camera((0, -3.2, 0), (0, 0, 0), lens=50)
    sc = bpy.context.scene

    def place(scene, *a):
        t = (scene.frame_current + scene.frame_subframe - 1) / FPS
        x, z = ball_at(P, min(t, t_last + 0.5))
        ball.location = (x, 0, z)
    bpy.app.handlers.frame_change_pre.clear()
    bpy.app.handlers.frame_change_pre.append(place)
    # follow cam (smoothed, keyed every 6 frames), then pull back over the whole tower
    zc = 0.0
    zs = [ -p[1] * S for p in pts]
    xs = [(p[0] - 540) * S for p in pts]
    f_end = int((t_last + 0.6) * FPS)
    for f in range(1, f_end, 6):
        x, z = ball_at(P, (f - 1) / FPS)
        zc = z if f == 1 else zc + (z - zc) * 0.55
        bl.key_cam(cam, f, (0.25, -3.4, zc + 0.35), (0.0, 0, zc - 0.15))
    zmid = (max(zs) + min(zs)) / 2
    span = max(max(zs) - min(zs), (max(xs) - min(xs)) * 16 / 9) + 1.0
    d = span / (2 * math.tan(math.atan(18 / 50))) * 1.05
    bl.key_cam(cam, f_end + 36, (0.6, -d, zmid + 0.2), (0.0, 0, zmid))
    bl.key_cam(cam, F, (0.65, -d * 1.03, zmid + 0.2), (0.0, 0, zmid))
    place(sc)
    events = [{"t": float(t), "kind": "note", "timbre": P["timbre"], "intensity": .85, "pitch": bp.midi_hz(m)} for (t, m) in hits]
    events += [{"t": float(t) + .002, "kind": "metal", "intensity": .12, "pitch": bp.midi_hz(m) * 2} for (t, m) in hits]
    return {"track": [], "events": events}
