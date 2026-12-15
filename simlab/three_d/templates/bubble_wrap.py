"""Bubble wrap: steel balls rain onto a sheet of bubble wrap in waves of 1, 3, 9, 27, 81. Every
landing on an intact bubble pops it (and the ball bounces lower, maybe popping another); balls
roll off the sheet. Then a heavy GOLD roller crushes everything that is left in one crackling
sweep. Ballistic flight with restitution per bounce; pops are exact to the landing frame."""
import functools
import json
import math

NAME = "bubble_wrap"
DIRECT = True
FPS = 30
G = 9.81
PITCH = 0.03
RB = 0.0125          # bubble radius
HB = 0.007           # bubble height
RBALL = 0.011


def sample_params(rng):
    return {"cols": 13, "rows": int(rng.choice([20, 22])), "waves": [1, 3, 9, 27, 81], "seed": int(rng.integers(1 << 30)),
            "surface": str(rng.choice(["#2a9d8f", "#e76f51", "#264653", "#ffb703", "#6d597a"])),
            "ball": str(rng.choice(["chrome", "glass", "color"])), "side": float(rng.uniform(-0.35, 0.35))}


def grid(P):
    xs = [(c - (P["cols"] - 1) / 2) * PITCH for c in range(P["cols"])]
    ys = [(r - (P["rows"] - 1) / 2) * PITCH for r in range(P["rows"])]
    return xs, ys


@functools.lru_cache(maxsize=4)
def _sim(key):
    import random
    P = json.loads(key)
    rng = random.Random(P["seed"])
    xs, ys = grid(P)
    nb = P["cols"] * P["rows"]
    pop_t = [None] * nb
    W2, D2 = xs[-1] + PITCH / 2, ys[-1] + PITCH / 2
    balls = []            # list of keyframe lists [(t, x, y, z)]
    t_w = 1.0
    wave_t = []
    for w, n in enumerate(P["waves"]):
        wave_t.append(t_w)
        for q in range(n):
            t0 = t_w + (q / max(1, n - 1)) * min(1.6, 0.25 * n ** 0.5) if n > 1 else t_w
            x, y = rng.uniform(-W2 * .9, W2 * .9), rng.uniform(-D2 * .9, D2 * .9)
            z = rng.uniform(0.45, 0.7)
            vx, vy = rng.uniform(-.12, .12), rng.uniform(-.12, .12)
            vz = 0.0
            t = t0
            keys = [(t, x, y, z)]
            for b in range(8):
                # fall to the surface: intact bubble top, or the flat film
                ci = round(x / PITCH + (P["cols"] - 1) / 2)
                ri = round(y / PITCH + (P["rows"] - 1) / 2)
                on_sheet = abs(x) < W2 and abs(y) < D2
                k = ri * P["cols"] + ci if (on_sheet and 0 <= ci < P["cols"] and 0 <= ri < P["rows"]) else None
                d = math.hypot(x - (xs[ci] if k is not None else 0), y - (ys[ri] if k is not None else 0)) if k is not None else 9
                zs = 0.0 if not on_sheet else (HB + RBALL if (k is not None and d < RB and (pop_t[k] is None)) else RBALL + 0.001)
                if not on_sheet:
                    zs = -0.6                                   # rolled off the table edge
                # solve z + vz t - g t^2 / 2 = zs
                a, bb, c = -G / 2, vz, z - zs
                disc = bb * bb - 4 * a * c
                tt = (-bb - math.sqrt(max(0, disc))) / (2 * a)
                steps = max(2, int(tt * FPS * 2))
                for s in range(1, steps + 1):
                    u = tt * s / steps
                    keys.append((t + u, x + vx * u, y + vy * u, z + vz * u - G * u * u / 2))
                t += tt
                x, y = x + vx * tt, y + vy * tt
                v_imp = -(vz - G * tt)
                z = zs
                if zs < 0:
                    break
                popped = k is not None and d < RB and pop_t[k] is None and (pop_t[k] is None)
                if popped and zs > RBALL + 0.002:
                    pop_t[k] = t
                e = 0.42 if popped else 0.5
                vz = e * v_imp
                if vz < 0.25:
                    # roll off the sheet along the current heading (slightly faster)
                    sp = math.hypot(vx, vy) + 1e-6
                    vx, vy = vx / sp * 0.35, vy / sp * 0.35
                    dist = max(W2 - abs(x), 0) / max(abs(vx), 1e-3) if abs(vx) > abs(vy) else max(D2 - abs(y), 0) / max(abs(vy), 1e-3)
                    T_roll = min(dist + 0.05, 3.0)
                    for s in range(1, int(T_roll * FPS) + 1):
                        u = s / FPS
                        keys.append((t + u, x + vx * u, y + vy * u, RBALL + HB * 0.85))
                    t += T_roll
                    x, y = x + vx * T_roll, y + vy * T_roll
                    keys.append((t + 0.4, x + vx * 0.4, y + vy * 0.4, -0.6))
                    break
            balls.append({"keys": keys, "wave": w})
        t_w += 2.0 + 0.6 * w
    # the roller sweeps along y and pops everything left
    t_roll0 = max(k["keys"][-1][0] for k in balls[-20:]) * 0 + t_w + 0.6
    roll_v = 0.28
    for k in range(nb):
        if pop_t[k] is None:
            r = k // P["cols"]
            # the roller comes TOWARD the camera (so its leading face is in view) and pops a bubble the
            # moment its curved face touches the dome: centre 0.03 m before the bubble centre
            pop_t[k] = t_roll0 + (D2 + 0.06 - ys[r] - 0.03) / roll_v
    t_end = t_roll0 + (2 * D2 + 0.25) / roll_v + 1.8
    return {"balls": balls, "pop": pop_t, "wave_t": wave_t, "t_roll0": t_roll0, "roll_v": roll_v, "t_end": t_end,
            "D2": D2, "W2": W2}


def simulate(P):
    return _sim(json.dumps(P, sort_keys=True))


def plan(P):
    return [{"frames": int(simulate(P)["t_end"] * FPS), "label": "", "sub": "", "single": True}]


def quality(P):
    s = simulate(P)
    by_ball = sum(1 for t in s["pop"] if t < s["t_roll0"])
    return 15 < s["t_end"] < 40 and by_ball >= 35


def facts(P):
    s = simulate(P)
    return {"bubbles": len(s["pop"]), "by_balls": sum(1 for t in s["pop"] if t < s["t_roll0"]), "topic": "bubble wrap"}


def hud(P, shot, t):
    s = simulate(P)
    n = sum(1 for x in s["pop"] if x <= t)
    wv = sum(1 for x in s["wave_t"] if x <= t)
    top = "Then the GOLD roller" if t >= s["t_roll0"] - 0.5 else (f"Wave {wv}: {P['waves'][wv - 1]} ball{'s' if P['waves'][wv - 1] > 1 else ''}" if wv else "1, 3, 9, 27, 81 balls")
    return [("Every ball pops a bubble", 200, 68), (top, 300, 54), (f"{n} / {len(s['pop'])} popped", 1760, 54)]


def build(P, shot, quality):
    import bpy
    from simlab.three_d import anim, bl
    s = simulate(P)
    F = shot["frames"]
    bl.reset(frames=F, samples=28, quality=quality)
    bpy.context.preferences.edit.keyframe_new_interpolation_type = "CONSTANT"   # bubble states switch on the frame
    bl.studio(P["surface"], light="soft")
    xs, ys = grid(P)
    W2, D2 = s["W2"], s["D2"]
    # table top in the surface colour + clear film
    film = bl.material("film", (0.95, 0.97, 1.0, 1), "glossy", rough=0.12)
    film.node_tree.nodes.get("Principled BSDF").inputs["Alpha"].default_value = 0.22
    sheet = bl.box("sheet", (2 * W2 + 0.01, 2 * D2 + 0.01, 0.0008), (0, 0, 0.0004))
    bl.assign(sheet, film)
    # one material; each bubble's state comes from its object colour (keyframed at the pop):
    # intact = clear glossy dome (alpha .34), popped = crumpled frosted film (alpha .8, rough)
    bub_m = bl.material("bubble", (0.97, 0.99, 1.0, 1), "glossy", rough=0.05)
    nt = bub_m.node_tree
    bsdf = nt.nodes.get("Principled BSDF")
    oi = nt.nodes.new("ShaderNodeObjectInfo")
    nt.links.new(oi.outputs["Color"], bsdf.inputs["Base Color"])
    nt.links.new(oi.outputs["Alpha"], bsdf.inputs["Alpha"])
    mr = nt.nodes.new("ShaderNodeMapRange")
    mr.inputs["From Min"].default_value = 0.62
    mr.inputs["From Max"].default_value = 0.14
    mr.inputs["To Min"].default_value = 0.04
    mr.inputs["To Max"].default_value = 0.5
    nt.links.new(oi.outputs["Alpha"], mr.inputs["Value"])
    nt.links.new(mr.outputs["Result"], bsdf.inputs["Roughness"])
    bump = nt.nodes.new("ShaderNodeBump")
    nz = nt.nodes.new("ShaderNodeTexNoise")
    nz.inputs["Scale"].default_value = 260.0
    nz.inputs["Detail"].default_value = 6.0
    nt.links.new(nz.outputs["Fac"], bump.inputs["Height"])
    mr2 = nt.nodes.new("ShaderNodeMapRange")
    mr2.inputs["From Min"].default_value = 0.62
    mr2.inputs["From Max"].default_value = 0.14
    mr2.inputs["To Min"].default_value = 0.0
    mr2.inputs["To Max"].default_value = 0.6
    nt.links.new(oi.outputs["Alpha"], mr2.inputs["Value"])
    nt.links.new(mr2.outputs["Result"], bump.inputs["Strength"])
    nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
    bpy.ops.mesh.primitive_uv_sphere_add(radius=1.0, segments=24, ring_count=12, location=(0, 0, 0))
    src = bpy.context.active_object
    bl.smooth(src)
    bl.assign(src, bub_m)
    for k, t_pop in enumerate(s["pop"]):
        r, c = divmod(k, P["cols"])
        o = src.copy()
        o.name = f"bub{k}"
        bpy.context.scene.collection.objects.link(o)
        o.location = (xs[c], ys[r], 0.0008)
        fp = int(math.floor(t_pop * FPS)) + 1          # frame showing the instant of the pop
        rz = (k * 2.3998) % (2 * math.pi)
        o.color = (0.97, 0.99, 1.0, 0.62)          # intact: bright, shiny dome
        o.keyframe_insert("color", frame=1)
        o.keyframe_insert("color", frame=max(1, fp))
        o.color = (0.9, 0.92, 0.95, 0.14)          # popped: flat, nearly see-through film
        o.keyframe_insert("color", frame=fp + 1)
        for (f, sxy, sz, rot) in ((1, RB, HB, 0.0), (fp, RB, HB, 0.0), (fp + 1, RB * 1.12, HB * 0.1, rz),
                                  (fp + 3, RB * 1.08, HB * 0.16, rz)):
            o.scale = (sxy, sxy * 0.92, sz)
            o.rotation_euler = (0, 0, rot)
            o.keyframe_insert("scale", frame=max(1, int(f)))
            o.keyframe_insert("rotation_euler", frame=max(1, int(f)))
    src.hide_render = True
    bpy.context.preferences.edit.keyframe_new_interpolation_type = "BEZIER"
    # balls: driven from their keyframe lists (sampled to frames)
    ball_m = {"chrome": bl.textured("ballc", "chrome"), "glass": bl.glass_material("ballg", tint="#e8f4ff", edge="#7fb0ff", density=8.0),
              "color": bl.material("ballp", "#ffffff", "glossy")}[P["ball"]]
    bsrc = anim.sphere_mesh("ballsrc", RBALL, seg=24)
    bl.assign(bsrc, ball_m)
    nb = len(s["balls"])
    objs = []
    for i in range(nb):
        o = bsrc.copy()
        o.name = f"ball{i}"
        bpy.context.scene.collection.objects.link(o)
        objs.append(o)
    bsrc.hide_render = True
    import bisect
    track, alive = [], []
    for f in range(F):
        t = f / FPS
        row, al = [], []
        for b in s["balls"]:
            ks = b["keys"]
            if t < ks[0][0] or t > ks[-1][0]:
                row.append(anim.PARK)
                al.append(False)
                continue
            j = max(0, bisect.bisect_right([k[0] for k in ks], t) - 1)
            j2 = min(len(ks) - 1, j + 1)
            u = 0 if ks[j2][0] == ks[j][0] else (t - ks[j][0]) / (ks[j2][0] - ks[j][0])
            row.append(tuple(ks[j][q] + (ks[j2][q] - ks[j][q]) * u for q in (1, 2, 3)))
            al.append(ks[j][3] > -0.5)
        track.append(row)
        alive.append(al)
    anim.drive(objs, track, alive=alive)
    # gold roller: rolls along -y (toward the camera) over the sheet
    bpy.ops.mesh.primitive_cylinder_add(radius=0.045, depth=2 * W2 + 0.08, location=(0, D2 + 0.3, 0.045), rotation=(0, math.pi / 2, 0))
    roll = bpy.context.active_object
    bl.smooth(roll)
    bl.assign(roll, bl.textured("roller", "gold"))
    roll.rotation_mode = "YXZ"             # Y first lays the cylinder along x, then X spins it about that axis
    # exact (sub-frame) keys: frame f shows time (f - 1) / FPS, the same clock the pop sounds use
    t0 = s["t_roll0"]
    t1 = t0 + (2 * D2 + 0.2) / s["roll_v"]
    bpy.context.preferences.edit.keyframe_new_interpolation_type = "LINEAR"     # constant roll speed = pops on time
    for t, y in ((0.0, D2 + 0.3), (max(0.0, t0 - 0.4), D2 + 0.3), (t0, D2 + 0.06), (t1, -D2 - 0.14)):
        roll.location = (0, y, 0.045)
        roll.rotation_euler = ((D2 + 0.3 - y) / 0.045, math.pi / 2, 0)       # rolls without slipping
        roll.keyframe_insert("location", frame=t * FPS + 1)
        roll.keyframe_insert("rotation_euler", frame=t * FPS + 1)
    bpy.context.preferences.edit.keyframe_new_interpolation_type = "BEZIER"
    cam = bl.camera((P["side"], -0.95, 0.95), (0, 0.02, 0), lens=42)
    events = []
    for t in s["pop"]:
        events.append({"t": t, "kind": "bubble", "intensity": .5 + .3 * ((hash(round(t, 4)) % 100) / 100)})
    for b in s["balls"]:
        events.append({"t": b["keys"][0][0], "kind": "whoosh", "intensity": .04})
    events.append({"t": s["t_roll0"], "kind": "thud", "intensity": .5})
    return {"track": [], "events": events}
