"""Domino spiral: several arms of dominoes spiral out from the centre and
topple in a real rigid-body chain reaction."""
import math

NAME = "domino"
FPS = 30

PALETTES = [
    {"bg": "#dcdde2", "ramp": ["#ff5e78", "#ffb35c", "#ffe066", "#7ee08a", "#59c3ff", "#9b7bff"]},
    {"bg": "#18191e", "ramp": ["#f72585", "#b5179e", "#7209b7", "#4361ee", "#4cc9f0"]},
    {"bg": "#f1ece4", "ramp": ["#264653", "#2a9d8f", "#e9c46a", "#f4a261", "#e76f51"]},
    {"bg": "#e7eef3", "ramp": ["#ffffff", "#ffffff"]},
]


def sample_params(rng):
    return {"arms": int(rng.choice([2, 3, 3, 4])), "per_arm": int(rng.integers(115, 135)),
            "palette": int(rng.integers(len(PALETTES))), "material": str(rng.choice(["glossy", "plastic", "ceramic"])),
            "twist": float(rng.uniform(0.55, 0.9)), "seconds": 16.0}


def plan(P):
    return [{"frames": int(P["seconds"] * FPS), "label": "", "sub": "", "single": True}]


def facts(P):
    return {"dominoes": P["arms"] * P["per_arm"], "arms": P["arms"]}


def build(P, shot, quality):
    import bpy
    from simlab.three_d import bl

    pal = PALETTES[P["palette"]]
    frames = shot["frames"]
    bl.reset(frames=frames, samples=40, quality=quality)
    dark = pal["bg"] < "#5"
    bl.studio(pal["bg"], light="dramatic" if dark else "soft", size=60, back_y=30)
    bl.rb_world(frames, substeps=12, iterations=20)
    floor = bl.box("floor_col", (80, 80, 1), (0, 0, -0.5))
    floor.hide_render = True
    bl.rb_add(floor, "PASSIVE", "BOX", friction=.8)

    W, D, H = 0.17, 0.035, 0.34          # domino size (m), 2x real scale for a stable sim
    gap = 0.19                           # spacing along the path
    mat = bl.material("dom", "#ffffff", P["material"], use_object_color=True)
    proto = bl.box("dom", (W, D, H), (0, 0, -5), bevel=0.006)
    bl.assign(proto, mat)
    bl.rb_add(proto, "ACTIVE", "BOX", mass=0.05, friction=.45, bounce=.05, margin=0.0005)
    ramp = pal["ramp"]
    objs = []
    arms, per = P["arms"], P["per_arm"]
    bspir = 0.36 * arms / (2 * math.pi) * P["twist"] / 0.7   # arm separation ~0.36 m
    rmax = 0.0
    for a in range(arms):
        base = 2 * math.pi * a / arms
        phi, r0 = 0.0, 0.42
        for i in range(per):
            r = r0 + bspir * phi
            x, y = r * math.cos(phi + base), r * math.sin(phi + base)
            # tangent of the Archimedean spiral
            tx = bspir * math.cos(phi + base) - r * math.sin(phi + base)
            ty = bspir * math.sin(phi + base) + r * math.cos(phi + base)
            yaw = math.atan2(ty, tx) - math.pi / 2
            first = i == 0
            tilt = -0.42 if first else 0.0   # the first domino of each arm leans and starts the chain
            z = H / 2 + (0.03 if first else 0.0)
            o = proto if not objs else bl.rb_clone(proto, f"d{a}_{i}", (x, y, z), (tilt, 0, yaw))
            if o is proto:
                o.location = (x, y, z)
                o.rotation_euler = (tilt, 0, yaw)
            f = i / (per - 1)
            idx = f * (len(ramp) - 1)
            k0, k1 = int(idx), min(int(idx) + 1, len(ramp) - 1)
            ca, cb = bl.hex_rgba(ramp[k0]), bl.hex_rgba(ramp[k1])
            t = idx - k0
            o.color = tuple(ca[q] * (1 - t) + cb[q] * t for q in range(3)) + (1,)
            objs.append(o)
            rmax = max(rmax, r)
            phi += gap / math.sqrt(r * r + bspir * bspir)
    cam_d = rmax * 2.6 + 1.2
    cam = bl.camera((0, -cam_d * 0.55, cam_d * 0.85), (0, 0, 0), lens=45)
    # slow push-in over the shot
    bl.key_cam(cam, 1, (0, -cam_d * 0.62, cam_d * 0.92), (0, 0, 0))
    bl.key_cam(cam, frames, (0, -cam_d * 0.5, cam_d * 0.78), (0, 0, 0))
    return {"track": objs, "sound": "wood", "events": [], "threshold": 0.9, "max_per_frame": 8}


def hud(P, shot, t):
    return [(f"{P['arms'] * P['per_arm']:,} dominoes", 250, 84)] if t < 4.0 else []
