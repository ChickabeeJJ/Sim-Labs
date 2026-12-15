"""Domino amplification: every domino is ~1.35x bigger than the one before. A 1 cm domino tips
over and, twenty-odd dominoes later, a 2.5 m GOLD domino comes crashing down. Each domino is
integrated as a rigid slab pivoting on its front edge under gravity; it strikes the next one when
its top edge reaches it (angular momentum handed on), and leans on its neighbour as that falls.
The camera pulls back as the scale explodes. Hook: "How big does the last one get?"."""
import functools
import json
import math

NAME = "domino_grow"
DIRECT = True
FPS = 30
G = 9.81


def sample_params(rng):
    return {"n": int(rng.choice([19, 20, 21])), "k": float(rng.uniform(1.29, 1.33)), "slow": 3.0, "h0": float(rng.uniform(0.01, 0.013)),
            "pal": int(rng.integers(0, 6)), "side": float(rng.uniform(-0.5, 0.5)), "bg": str(rng.choice(["#d9d9de", "#efe7dc", "#1b1c22"]))}


@functools.lru_cache(maxsize=4)
def _sim(key):
    P = json.loads(key)
    n, k = P["n"], P["k"]
    h = [P["h0"] * k ** i for i in range(n)]
    th = [x * 0.17 for x in h]
    x_back = [0.0]
    for i in range(1, n):
        gap = 0.58 * h[i - 1]
        x_back.append(x_back[-1] + th[i - 1] + gap)
    dt = 1 / 2400
    theta = [0.0] * n
    omega = [0.0] * n
    started = [None] * n
    hit = [None] * n
    lean = [None] * n
    lead = 0.12                                          # starts almost at once: no dead air
    started[0] = lead

    def w_tip(i):
        """Angular speed that carries domino i over its balance point (plus margin)."""
        hh, tt = h[i], th[i]
        L = math.sqrt(hh * hh + tt * tt)
        return 1.25 * math.sqrt(3 * G * (L - hh) / (hh * hh + tt * tt))
    omega[0] = 3.2 * w_tip(0)                             # a firm forward flick: it tips straight away, never stalls
    t = lead
    rec = []
    f_next = 0.0
    done_t = None
    while t < lead + 40:
        for i in range(n):
            if started[i] is None or theta[i] >= math.pi / 2 - 1e-4:
                continue
            if hit[i] is not None and i + 1 < n:
                continue                                 # leaning on the next one (handled below)
            hh, tt = h[i], th[i]
            acc = 3 * G / (2 * (hh * hh + tt * tt)) * (hh * math.sin(theta[i]) - tt * math.cos(theta[i]))
            omega[i] += acc * dt
            theta[i] += omega[i] * dt
            if i + 1 < n and hit[i] is None:
                gap = x_back[i + 1] - (x_back[i] + th[i])
                if h[i] * math.sin(theta[i]) >= gap:
                    hit[i] = t
                    lean[i] = theta[i]
                    started[i + 1] = t
                    # angular momentum handed on (inelastic), never too little to tip a bigger one
                    I_i = (h[i] ** 2 + th[i] ** 2) / 3 * h[i] ** 3
                    I_j = (h[i + 1] ** 2 + th[i + 1] ** 2) / 3 * h[i + 1] ** 3
                    w_j = 0.55 * I_i * omega[i] / I_j * (h[i] / h[i + 1]) ** -2
                    omega[i + 1] = max(w_j, w_tip(i + 1))
            if theta[i] >= math.pi / 2 - 0.02 and i == n - 1:
                theta[i] = math.pi / 2 - 0.02
                done_t = done_t or t
        # leaners follow the domino they rest on down to a resting angle
        for i in range(n - 1):
            if hit[i] is None:
                continue
            rest = math.acos(min(1.0, th[i + 1] * 1.05 / h[i]))
            prog = min(1.0, theta[i + 1] / (math.pi / 2 - 0.02))
            theta[i] = lean[i] + (rest - lean[i]) * prog ** 1.5
        if t >= f_next:
            rec.append(list(theta))
            f_next += 1 / (FPS * P["slow"])
        t += dt
        if done_t is not None and t > done_t + 1.3:
            break
    sl = P["slow"]                                   # played back in slow motion
    return {"h": h, "th": th, "x_back": x_back, "theta": rec, "hit": [x * sl if x is not None else None for x in hit],
            "started": [x * sl if x is not None else None for x in started], "done_t": done_t * sl if done_t else None}


def simulate(P):
    return _sim(json.dumps(P, sort_keys=True))


def plan(P):
    s = simulate(P)
    return [{"frames": len(s["theta"]), "label": "", "sub": "", "single": True}]


def quality(P):
    s = simulate(P)
    return s["done_t"] is not None and all(x is not None for x in s["hit"][:-1]) and 14 < len(s["theta"]) / FPS < 40


def _size(m):
    return f"{m * 100:.0f} cm" if m < 1 else f"{m:.1f} m"


def facts(P):
    s = simulate(P)
    return {"dominoes": P["n"], "first": _size(s["h"][0]), "last": _size(s["h"][-1]), "factor": round(P["k"], 2),
            "topic": "domino amplification"}


def hud(P, shot, t):
    s = simulate(P)
    cur = max([i for i, st in enumerate(s["started"]) if st is not None and st <= t] or [0])
    items = [(f"Each domino is {P['k']:.2f}x bigger", 210, 66)]
    items.append((f"Domino {cur + 1}: {_size(s['h'][cur])}", 320, 58))
    return items


def build(P, shot, quality):
    import bpy
    from simlab.three_d import anim, bl, kit
    s = simulate(P)
    bl.reset(frames=shot["frames"], samples=28, quality=quality)
    dark = P["bg"] == "#1b1c22"
    bl.studio(P["bg"], light="dramatic" if dark else "soft", size=60, back_y=12.0)
    pal = kit.PALS[P["pal"] % len(kit.PALS)]["cols"]
    n = P["n"]
    objs, rots, locs = [], [], []
    for i in range(n):
        h, th = s["h"][i], s["th"][i]
        wdt = h * 0.5
        # pivot (front-bottom edge) at the object origin: mesh offset so it rotates about it
        bpy.ops.mesh.primitive_cube_add(size=1, location=(0, 0, 0))
        o = bpy.context.active_object
        o.name = f"dom{i}"
        o.scale = (th, wdt, h)
        bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
        for v in o.data.vertices:
            v.co.x -= th / 2
            v.co.z += h / 2
        bv = o.modifiers.new("bev", "BEVEL")
        bv.width = th * 0.08
        bv.segments = 3
        last = i == n - 1
        if last:
            m = bl.textured(f"dm{i}", "gold")
        else:
            m = bl.material(f"dm{i}", pal[i % len(pal)], "glossy")
        bl.assign(o, m)
        o.location = (s["x_back"][i] + th, 0, 0)
        objs.append(o)
    F = len(s["theta"])
    track = [[(s["x_back"][i] + s["th"][i], 0.0, 0.0) for i in range(n)] for _ in range(F)]
    rot = [[(0.0, s["theta"][f][i], 0.0) for i in range(n)] for f in range(F)]
    anim.drive(objs, track, rot=rot)
    # camera: framed on the domino that is falling now, pulling back as they grow
    cam = bl.camera((0, -1, 0.2), (0, 0, 0), lens=40)
    cam.data.clip_start = 0.0005
    cam.data.clip_end = 200
    for i in range(n):
        st = s["started"][i]
        if st is None:
            continue
        h = s["h"][i]
        x = s["x_back"][i] + s["th"][i] + h * 0.4
        d = h * 3.4 + 0.05
        f = max(1, int(st * FPS))
        bl.key_cam(cam, f, (x + P["side"] * d - d * 0.35, -d, h * 0.9 + d * 0.18), (x, 0, h * 0.45))
    h = s["h"][-1]
    x = s["x_back"][-1] + s["th"][-1] + h * 0.5
    d = h * 2.6
    bl.key_cam(cam, F, (x + P["side"] * d - d * 0.5, -d * 1.1, h * 0.7), (x - h * 0.1, 0, h * 0.25))
    events = []
    for i in range(n):
        if s["hit"][i] is not None:
            events.append({"t": s["hit"][i], "kind": "wood", "intensity": min(1, .35 + i * .03), "pitch": 1600 / (1.15 ** i)})
    if s["done_t"]:
        events.append({"t": s["done_t"], "kind": "thud", "intensity": 1})
        events.append({"t": s["done_t"] + .01, "kind": "metal", "intensity": .7, "pitch": 160.0})
        events.append({"t": s["done_t"] + .4, "kind": "note", "timbre": "bell", "intensity": .6, "pitch": 523.25})
    return {"track": [], "events": events}
