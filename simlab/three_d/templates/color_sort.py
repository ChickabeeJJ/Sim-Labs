"""Color sort machine: a rail of mixed marbles feeds one at a time (a kicker lifts the front one over a stop); a sensor reads each
marble's colour and a pivoting chute swings to that colour's glass tube. The tubes fill into a
rainbow and the last marble of each tube is GOLD. Marbles, the queue rail, kicker escapement and the
swinging chute are all simulated in the plane of the machine (C engine, moving walls push the
marbles), then replayed in Blender. Hook: "Watch it sort every marble"."""
import functools
import json
import math

NAME = "color_sort"
DIRECT = True
FPS = 30
G = 9810.0                      # mm/s^2
R = 11.0                        # marble radius (mm)
PIV = (0.0, 1010.0)             # chute pivot (x, z) mm
LEN = 330.0                     # chute length
TUBE_TOP, TUBE_BOT = 640.0, 360.0     # short tubes: marbles stack in a neat single column
COLS = ["#ff4d5e", "#ff9f1c", "#ffd23f", "#2ecf72", "#3d7bff", "#a35cff"]


def sample_params(rng):
    k = int(rng.choice([4, 5]))
    return {"k": k, "per": 9 if k == 4 else 7, "seed": int(rng.integers(1 << 30)), "glass": False,
            "bg": str(rng.choice(["#1b1c22", "#14161d", "#efe7dc"])), "side": float(rng.uniform(-0.3, 0.3))}


def tubes_x(P):
    k = P["k"]
    sp = 92.0
    return [(i - (k - 1) / 2) * sp for i in range(k)]


def _target_angle(P, ci):
    tx = tubes_x(P)[ci]
    # chute end must be above the tube: angle from vertical-down
    return math.asin(max(-0.95, min(0.95, tx / LEN)))


@functools.lru_cache(maxsize=4)
def _sim(key):
    import numpy as np
    from simlab.common.phys2d import World, polyline_caps
    P = json.loads(key)
    rng = np.random.default_rng(P["seed"])
    k, per = P["k"], P["per"]
    n = k * per
    colors = np.repeat(np.arange(k), per)
    rng.shuffle(colors)
    w = World(gravity=(0, G), e_ball=0.2, mu_ball=0.15, damping=0.05, cap=n + 8)
    w.bounds = None
    Y = lambda z: -z                     # engine y (down) from z (up)
    # static walls: inclined queue rail ending at a stop pin, funnel to the pivot, tubes
    st = []
    ANG = math.radians(16)
    L = (n + 2) * (2 * R + 1.5) + 40
    rail = [(-40 - L * math.cos(ANG), Y(1300 + L * math.sin(ANG))), (-40, Y(1300))]
    st.append(polyline_caps(rail, 4))
    st.append(polyline_caps([(-36, Y(1296)), (-36, Y(1300 + 2 * R + 2))], 4))
    st.append(polyline_caps([(40, Y(1420)), (40, Y(1130)), (60, Y(1110))], 4))     # backstop over the funnel
    tx = tubes_x(P)
    for x in tx:
        hw = R + 5.5     # wall capsules are 4 mm thick: 1.5 mm play, so marbles stack in one column
        st.append(polyline_caps([(x - 44, Y(TUBE_TOP + 60)), (x - hw, Y(TUBE_TOP)), (x - hw, Y(TUBE_BOT))], 4))
        st.append(polyline_caps([(x + 44, Y(TUBE_TOP + 60)), (x + hw, Y(TUBE_TOP)), (x + hw, Y(TUBE_BOT))], 4))
    st.append(polyline_caps([(tx[0] - 80, Y(TUBE_BOT - 5)), (tx[-1] + 80, Y(TUBE_BOT - 5))], 5))
    static = np.vstack(st)
    # marbles queue on the rail, touching, front one against the stop
    idx = []
    for i in range(n):
        d = 40 + i * (2 * R + 1.2)
        idx.append(w.add(-40 - d * math.cos(ANG) - 6, Y(1300 + d * math.sin(ANG) + R + 4), R)[0])
    KZ0 = 1290.0

    def kicker(kz):
        return np.array([[-56.0, Y(kz + 4), -43.0, Y(kz), 3.0]])
    ang, ang_v = 0.0, 0.0
    target = 0.0

    def chute(a):
        # channel walls (two rails) from the pivot, angle a from straight down
        dx, dz = math.sin(a), -math.cos(a)
        nx, nz = math.cos(a), math.sin(a)
        p0 = np.array(PIV)
        out = []
        for side in (-1, 1):
            off = side * (R + 6)
            a0 = p0 + np.array([nx, nz]) * off
            a1 = a0 + np.array([dx, dz]) * LEN
            out.append([a0[0], Y(a0[1]), a1[0], Y(a1[1]), 4.0])
        # funnel lips above the pivot
        out.append([-60, Y(1110), -(R + 6), Y(PIV[1]), 4.0])
        out.append([60, Y(1110), (R + 6), Y(PIV[1]), 4.0])
        return np.array(out)

    dt = 1 / 120
    # settle the hopper
    w.set_walls(np.vstack([static, kicker(KZ0), chute(0.0)]), e=0.2, f=0.02)
    for _ in range(240):
        w.step(dt, substeps=4, iters=4)
    F = 0
    track, alive, angles, events, kzs = [], [], [], [], []
    released = []
    sensed = set()
    queue_col = []
    t = 0.0
    kick_t = None
    fl_t = None
    landed = [0] * k
    done_tubes = []
    kz = KZ0
    next_release = 1.0
    in_flight = None
    done_t = None
    tube_count = [0] * k
    gold_flags = {}
    while t < 70:
        # escapement: the kicker lifts the front marble over the stop pin (one per kick)
        if t >= next_release and in_flight is None and kick_t is None and len(released) < n:
            kick_t = t
            next_release = t + 10
        if kick_t is not None:
            ph = t - kick_t
            tgt = KZ0 + (2 * R + 30) * min(1, ph / 0.08) if ph < 0.14 else KZ0
            if ph >= 0.2:
                kick_t = None
                if in_flight is None:            # nothing sensed yet: wait for the fall, re-kick only if empty
                    next_release = t + 0.6
        else:
            tgt = KZ0
        kv = (tgt - kz) / dt
        kz = tgt
        walls = [static, chute(ang), kicker(kz)]
        # chute wall velocities (mid-rail) so the swinging chute pushes marbles properly
        vel = np.zeros((2, 2))
        vel[:] = (LEN / 2 * ang_v * math.cos(ang), -LEN / 2 * ang_v * math.sin(ang))
        allw = np.vstack(walls)
        v_all = np.zeros((len(allw), 2))
        v_all[len(static):len(static) + 2] = vel[:2]
        v_all[-1] = (0, -kv)
        w.set_walls(allw, vel=v_all, e=0.2, f=0.02)
        w.step(dt, substeps=4, iters=4)
        # sensor in the feed tube
        for i in idx:
            z = -w.y[i]
            if i not in sensed and z < PIV[1] + 70 and abs(w.x[i]) < 70 and w.x[i] > -30:
                sensed.add(i)
                released.append(i)
                in_flight = i
                next_release = t + 10
                c = int(colors[i])
                target = _target_angle(P, c)
                events.append({"t": t, "kind": "tick", "intensity": .35, "pitch": 2600.0})
                tube_count[c] += 1
                if tube_count[c] == per:
                    gold_flags[i] = True
        # chute servo: fast, smooth, capped speed
        err = target - ang
        ang_v = max(-7.0, min(7.0, err * 18))
        ang += ang_v * dt
        if in_flight is not None:
            fl_t = fl_t if fl_t is not None else t
        else:
            fl_t = None
        if in_flight is not None and (-w.y[in_flight] < TUBE_TOP + 30 or t - fl_t > 1.5):
            c_ = int(colors[in_flight])
            # clink pitched by colour, stepping up as that tube fills (a little tune per tube)
            base = [523.25, 587.33, 659.25, 783.99, 880.0][c_ % 5]
            events.append({"t": t, "kind": "glass", "intensity": .45, "pitch": base * 2 ** (landed[c_] / 12)})
            landed[c_] += 1
            if landed[c_] == per:
                done_tubes.append((t, c_))
                events.append({"t": t + .05, "kind": "note", "timbre": "bell", "intensity": .7, "pitch": base * 2})
            in_flight = None
            # the machine speeds up as it goes (but never faster than the chute can swing)
            next_release = t + max(0.05, 0.35 - len(released) * 0.008)
        t += dt
        if int(round(t * 120)) % 4 == 0:
            track.append(np.c_[w.x[: w.n], w.y[: w.n]].astype(np.float32).copy())
            angles.append(ang)
            kzs.append(kz)
        if len(released) == n and in_flight is None and done_t is None:
            done_t = t
        if done_t is not None and t > done_t + 2.5:
            break
    if done_t is not None:
        for q in range(6):
            events.append({"t": done_t + .15 + q * .12, "kind": "note", "timbre": "bell", "intensity": .6, "pitch": 523.25 * 2 ** ([0, 4, 7, 12, 16, 19][q] / 12)})
    return {"track": np.array(track), "angles": angles, "done_tubes": done_tubes, "kz": kzs, "rail": rail, "colors": colors.tolist(), "gold": sorted(gold_flags),
            "events": events, "done_t": done_t, "frames": len(track), "n": n}


def simulate(P):
    return _sim(json.dumps(P, sort_keys=True))


def plan(P):
    return [{"frames": simulate(P)["frames"], "label": "", "sub": "", "single": True}]


def quality(P):
    import numpy as np
    s = simulate(P)
    if s["done_t"] is None or not (15 < s["done_t"] < 50):
        return False
    # every marble ended in its own colour's tube
    last = s["track"][-1]
    tx = tubes_x(P)
    for i, c in enumerate(s["colors"]):
        x, z = last[i][0], -last[i][1]
        if not (abs(x - tx[c]) < R + 6 and z < TUBE_TOP):
            return False
    return True


def facts(P):
    return {"marbles": P["k"] * P["per"], "colors": P["k"], "topic": "colour sorting machine"}


def hud(P, shot, t):
    s = simulate(P)
    i = min(len(s["track"]) - 1, int(t * FPS))
    last = s["track"][i]
    done = sum(1 for q in range(s["n"]) if -last[q][1] < TUBE_TOP + 5)
    return [("Watch it sort every marble", 200, 66), (f"{done} / {s['n']} sorted", 300, 54)]


def build(P, shot, quality):
    import bpy
    import numpy as np
    from simlab.three_d import anim, bl, kit
    s = simulate(P)
    F = shot["frames"]
    bl.reset(frames=F, samples=28, quality=quality)
    dark = P["bg"] in ("#1b1c22", "#14161d")
    bl.studio(P["bg"], light="dramatic" if dark else "soft")
    mm = 0.001
    zoff = 0.0
    # marbles
    srcs = []
    for c in range(P["k"]):
        src = anim.sphere_mesh(f"ms{c}", R * mm, seg=32)
        bl.assign(src, bl.glass_material(f"mg{c}", tint=COLS[c], edge="#ffffff", density=14.0) if P["glass"]
                  else bl.material(f"mp{c}", COLS[c], "glossy"))
        srcs.append(src)
    gsrc = anim.sphere_mesh("msg", R * mm, seg=32)
    bl.assign(gsrc, bl.textured("mgold", "gold"))
    objs = []
    gold = set(s["gold"])
    for i, c in enumerate(s["colors"]):
        o = (gsrc if i in gold else srcs[c]).copy()
        o.name = f"m{i}"
        bpy.context.scene.collection.objects.link(o)
        objs.append(o)
    for src in srcs + [gsrc]:
        src.hide_render = True
    T = s["track"]
    track = np.zeros((T.shape[0], T.shape[1], 3), np.float32)
    track[..., 0] = T[..., 0] * mm
    track[..., 2] = -T[..., 1] * mm + zoff
    # machine parts, drawn from the same segments the physics uses
    metal = bl.textured("frame", "brushed")
    glass = bl.glass_material("tube", tint="#f4f8ff", edge="#bcd3ff", density=1.5)
    # tubes: thin clear acrylic - transmissive with a low IOR so they stay see-through, not mirror-dark
    # (alpha, not refraction: refractive glass blocks direct light in Cycles and the marbles go black)
    tube_m = bl.material("tubeclear", "#ffffff", "glossy", rough=0.03)
    tb = tube_m.node_tree.nodes.get("Principled BSDF")
    tb.inputs["Alpha"].default_value = 0.07
    dep = (2 * R + 10) * mm

    def seg(x0, z0, x1, z1, th, mat, d=dep):
        L = math.hypot(x1 - x0, z1 - z0)
        o = bl.box("seg", ((L + th) * mm, d, th * mm), ((x0 + x1) / 2 * mm, 0, (z0 + z1) / 2 * mm), bevel=0.0015)
        o.rotation_euler = (0, -math.atan2(z1 - z0, x1 - x0), 0)
        bl.assign(o, mat)
        return o
    (rx0, ry0), (rx1, ry1) = s["rail"]
    seg(rx0, -ry0 - 4, rx1, -ry1 - 4, 8, metal)                         # queue rail
    for yy in (-dep / 2 - 0.003, dep / 2 + 0.003):                    # side guides keep the queue in line
        o = seg(rx0, -ry0 + R, rx1, -ry1 + R, 4, glass, d=0.004)
        o.location.y = yy
    seg(-36, 1294, -36, 1300 + 2 * R + 4, 8, metal)                  # stop pin
    seg(40, 1420, 40, 1130, 6, glass)
    seg(40, 1130, 60, 1110, 6, glass)
    seg(-60, 1110, -(R + 6), PIV[1], 6, glass)
    seg(60, 1110, (R + 6), PIV[1], 6, glass)
    for x in tubes_x(P):
        hw = R + 5.5     # wall capsules are 4 mm thick: 1.5 mm play, so marbles stack in one column
        seg(x - 44, TUBE_TOP + 60, x - hw, TUBE_TOP, 4, glass)
        seg(x + 44, TUBE_TOP + 60, x + hw, TUBE_TOP, 4, glass)
        bpy.ops.mesh.primitive_cylinder_add(radius=(hw - 2.5) * mm, depth=(TUBE_TOP - TUBE_BOT) * mm, end_fill_type="NOTHING",
                                            location=(x * mm, 0, (TUBE_TOP + TUBE_BOT) / 2 * mm))
        o = bpy.context.active_object
        bpy.ops.object.shade_smooth()
        sol = o.modifiers.new("wall", "SOLIDIFY")
        sol.thickness = 0.0012
        bl.assign(o, tube_m)
    tx_ = tubes_x(P)
    full_at = {c_: t_ for (t_, c_) in s["done_tubes"]}
    for ci, x in enumerate(tx_):
        cm = bl.material(f"cap{ci}", COLS[ci], "glossy", rough=.25)
        bsdf = cm.node_tree.nodes.get("Principled BSDF")
        bsdf.inputs["Emission Color"].default_value = bl.hex_rgba(COLS[ci])
        em = bsdf.inputs["Emission Strength"]
        fz = int(full_at.get(ci, 999) * FPS) + 1
        for (f, v) in ((1, 0.0), (fz, 0.0), (fz + 3, 4.0), (fz + 20, 1.2)):
            em.default_value = v
            em.keyframe_insert("default_value", frame=max(1, min(f, F)))
        bpy.ops.mesh.primitive_cylinder_add(radius=(R + 14) * mm, depth=0.022, location=(x * mm, 0, (TUBE_BOT - 6) * mm))
        bpy.ops.object.shade_smooth()
        bl.assign(bpy.context.active_object, cm)
        bpy.ops.mesh.primitive_torus_add(major_radius=(R + 11) * mm, minor_radius=0.0025, location=(x * mm, 0, TUBE_TOP * mm))
        bl.assign(bpy.context.active_object, cm)
    base = bl.box("base", ((tx_[-1] - tx_[0]) * mm + 0.16, 0.08, 0.05), (0, 0, (TUBE_BOT - 30) * mm), bevel=0.006)
    bl.assign(base, metal)
    kick = bl.box("kicker", (14 * mm, dep, 6 * mm), (-49.5 * mm, 0, 1290 * mm), bevel=0.001)
    kick.rotation_euler = (0, math.atan2(4, 13), 0)
    bl.assign(kick, bl.material("kickm", "#e8b04a", "metal", rough=.2))
    kzs = s["kz"]
    # swinging chute: a U channel parented to an empty at the pivot
    piv = bpy.data.objects.new("pivot", None)
    bpy.context.scene.collection.objects.link(piv)
    piv.location = (PIV[0] * mm, 0, PIV[1] * mm)
    ch = bl.box("chute", ((2 * R + 16) * mm, 0.04, LEN * mm), (0, 0, -LEN / 2 * mm), bevel=0.004)
    inner = bl.box("chute_in", ((2 * R + 6) * mm, 0.05, LEN * mm + 0.01), (0, -0.01, -LEN / 2 * mm))
    mod = ch.modifiers.new("cut", "BOOLEAN")
    mod.object = inner
    mod.operation = "DIFFERENCE"
    inner.hide_render = True
    ch.parent = piv
    bl.assign(ch, bl.material("chutem", "#e8b04a", "metal", rough=.2))
    angles = s["angles"]

    def extra(f):
        i0 = int(f)
        i1 = min(len(angles) - 1, i0 + 1)
        u = f - i0
        a = angles[i0] + (angles[i1] - angles[i0]) * u
        piv.rotation_euler = (0, -a, 0)
        kk = kzs[i0] + (kzs[i1] - kzs[i0]) * u
        kick.location.z = (kk + 1) * mm
    anim.drive(objs, track, extra=extra)
    xmin = (tx_[0] - 120) * mm
    xmax = (tx_[-1] + 120) * mm
    cam = kit.frame(xmin, xmax, (TUBE_BOT - 60) * mm, 1.58, lens=45, side=P["side"] * 0.25, tilt=0.05, text_room=0.14)
    # slow push-in toward the tubes over the whole video
    try:
        import mathutils
        start = cam.location.copy()
        tgt = mathutils.Vector((0.0, 0.0, (TUBE_BOT + TUBE_TOP) / 2 * mm))
        end = start + (tgt - start) * 0.22
        cam.keyframe_insert("location", frame=1)
        cam.location = end
        cam.keyframe_insert("location", frame=F)
    except Exception:
        pass
    anim.no_motion_blur()
    return {"track": [], "events": s["events"]}
