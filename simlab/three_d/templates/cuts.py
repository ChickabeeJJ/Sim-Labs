"""1 cut vs N cuts: a block is cut into a grid of pieces, sits on a narrow
pedestal and collapses under real rigid-body physics. One stage per cut count."""
NAME = "cuts"
STAGE_FRAMES = 135

PALETTES = [
    {"bg": "#d9d9de", "colors": ["#ff5e78", "#ffb35c", "#ffe066", "#7ee08a", "#59c3ff", "#9b7bff"]},
    {"bg": "#1b1c22", "colors": ["#ff6fa3", "#ff9f4a", "#ffd85e", "#5ee6c9", "#4aa8ff"]},
    {"bg": "#efe7dc", "colors": ["#e76f51", "#f4a261", "#e9c46a", "#2a9d8f", "#264653"]},
    {"bg": "#e6ecf2", "colors": ["#4361ee", "#4cc9f0", "#7209b7", "#f72585"]},
    {"bg": "#202124", "colors": ["#e0e0e0", "#bdbdbd", "#9e9e9e"]},
]


def sample_params(rng):
    sets = [[1, 3, 6, 9], [1, 4, 8, 12], [1, 2, 5, 10], [1, 3, 7, 11]]
    return {"cuts": [int(x) for x in sets[int(rng.integers(len(sets)))]],
            "palette": int(rng.integers(len(PALETTES))),
            "material": str(rng.choice(["plastic", "glossy", "metal", "ceramic", "rubber", "marble", "concrete", "gold"])),
            "pedestal_r": float(rng.uniform(.22, .32)), "drop": float(rng.uniform(.15, .35)),
            "color_mode": str(rng.choice(["gradient", "gradient", "checker", "random"])),
            "cam_side": float(rng.uniform(-1.2, 1.2))}


def plan(P):
    shots = []
    for c in P["cuts"]:
        pieces = (c + 1) ** 3
        shots.append({"frames": STAGE_FRAMES, "label": f"{c} cut{'s' if c > 1 else ''}",
                      "sub": f"{pieces:,} pieces", "cuts": c})
    return shots


SOUND = {"plastic": "wood", "glossy": "wood", "metal": "metal", "ceramic": "glass", "rubber": "thud",
         "marble": "crack", "concrete": "crack", "gold": "metal"}


def facts(P):
    return {"cuts": P["cuts"], "max_pieces": (P["cuts"][-1] + 1) ** 3, "material": P["material"]}


def build(P, shot, quality):
    import math
    import random
    from simlab.three_d import bl

    pal = PALETTES[P["palette"]]
    c = shot["cuts"]
    n = c + 1
    frames = shot["frames"]
    bl.reset(frames=frames, samples=40, quality=quality)
    bl.studio(pal["bg"], light="dramatic" if pal["bg"] < "#5" else "soft")
    rbw = bl.rb_world(frames, substeps=24 if n < 10 else 16, iterations=24)

    import bpy
    bpy.ops.mesh.primitive_cylinder_add(radius=P["pedestal_r"], depth=0.9, location=(0, 0, 0.45), vertices=64)
    ped = bpy.context.active_object
    bl.smooth(ped)
    bl.assign(ped, bl.material("pedestal", pal["bg"], "plastic", rough=.45))
    bl.rb_add(ped, "PASSIVE", "CYLINDER", friction=.7)
    # floor collider (cyclorama is visual only)
    floor = bl.box("floor_col", (40, 40, 1), (0, 0, -0.5))
    floor.hide_render = True
    bl.rb_add(floor, "PASSIVE", "BOX", friction=.6)

    L = 1.0
    gap = 0.004 if n < 8 else 0.003
    s = L / n - gap
    if P["material"] in ("marble", "concrete", "gold"):
        mat = bl.textured("pieces", P["material"])
    else:
        mat = bl.material("pieces", "#ffffff", P["material"], use_object_color=True)
    proto = bl.box("piece", (s, s, s), (0, 0, -10), bevel=min(0.012, s * 0.08))
    bl.assign(proto, mat)
    mass = max(0.05, 600 * s ** 3)
    bl.rb_add(proto, "ACTIVE", "BOX", mass=mass, friction=.55, bounce=.12 if P["material"] != "rubber" else .45)
    base_z = 0.9 + P["drop"] + s / 2
    cols = pal["colors"]
    rnd = random.Random(c * 7 + P["palette"])
    objs = []
    for i in range(n):
        for j in range(n):
            for k in range(n):
                x = (i - (n - 1) / 2) * (L / n)
                y = (j - (n - 1) / 2) * (L / n)
                z = base_z + k * (L / n)
                o = proto if not objs else bl.rb_clone(proto, f"p{i}_{j}_{k}", (x, y, z))
                if o is proto:
                    o.location = (x, y, z)
                if P["color_mode"] == "gradient":
                    f = (i + j + k) / max(1, 3 * (n - 1))
                    idx = f * (len(cols) - 1)
                    a, b = int(idx), min(int(idx) + 1, len(cols) - 1)
                    ca, cb = bl.hex_rgba(cols[a]), bl.hex_rgba(cols[b])
                    t = idx - a
                    o.color = tuple(ca[q] * (1 - t) + cb[q] * t for q in range(3)) + (1,)
                elif P["color_mode"] == "checker":
                    o.color = bl.hex_rgba(cols[(i + j + k) % 2 * (len(cols) - 1)])
                else:
                    o.color = bl.hex_rgba(rnd.choice(cols))
                objs.append(o)
    # hold the block still for a beat (kinematic), then release
    release = 14
    for o in objs:
        o.rigid_body.kinematic = True
        o.rigid_body.keyframe_insert("kinematic", frame=1)
        o.rigid_body.keyframe_insert("kinematic", frame=release - 1)
        o.rigid_body.kinematic = False
        o.rigid_body.keyframe_insert("kinematic", frame=release)

    side = P["cam_side"]
    bl.camera((side, -4.6, 2.35), (0, 0, 0.8), lens=50)
    events = []
    for q in range(min(c, 12)):
        events.append({"t": round(0.08 + q * 0.035, 3), "kind": "slice", "intensity": .7})
    return {"track": objs, "sound": SOUND[P["material"]], "events": events, "threshold": 1.0}
