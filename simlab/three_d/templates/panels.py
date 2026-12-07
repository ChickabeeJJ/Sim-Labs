"""Glass vs ice vs wood vs brick vs foam vs steel: the same ball rolls off a ramp
into a panel of each material. Breakable panels are cells held by breakable joints."""
NAME = "panels"
STAGE_FRAMES = 100
MATS = ["glass", "ice", "wood", "brick", "foam", "steel", "tiles"]


def sample_params(rng):
    from simlab.three_d import kit
    order = list(rng.permutation(MATS))[:int(rng.integers(5, 8))]
    return {"mats": [str(m) for m in order], "pal": kit.pal_param(rng), "ball": str(rng.choice(["chrome", "gold", "brushed"])),
            "ramp_h": float(rng.uniform(1.4, 1.8))}


def plan(P):
    return [{"frames": STAGE_FRAMES, "label": m.capitalize(), "sub": "", "mat": m, "i": i} for i, m in enumerate(P["mats"])]


def facts(P):
    return {"stages": [s["label"] for s in plan(P)], "topic": "materials"}


def _material(bl, m):
    if m == "glass":
        return bl.glass_material("glass")
    if m == "ice":
        return bl.glass_material("ice", tint="#eef8ff", edge="#7fbfe8", density=5.0, rough=0.07, ior=1.31)
    return {"wood": lambda: bl.material("wood", "#b07a4a", "plastic", rough=.55),
            "brick": lambda: bl.material("brick", "#b5523b", "stone", rough=.85),
            "foam": lambda: bl.material("foam", "#ffd166", "rubber"),
            "steel": lambda: bl.textured("steel", "brushed"),
            "tiles": lambda: bl.material("tiles", "#f1f1ee", "ceramic")}[m]()


def build(P, shot, quality):
    import bpy
    from simlab.three_d import bl, kit
    pal = kit.setup(P, shot, quality)
    frames = shot["frames"]
    m = shot["mat"]
    W, Hh, X = 1.0, 1.0, 0.75
    frame_m = bl.material("frame", "#2b2b30", "metal", rough=.35)
    posts = []
    for y in (-W / 2 - 0.03, W / 2 + 0.03):
        p = bl.box("post", (0.06, 0.06, Hh + 0.1), (X, y, (Hh + 0.1) / 2))
        bl.assign(p, frame_m)
        posts.append(p)
    top = bl.box("beam", (0.06, W + 0.12, 0.06), (X, 0, Hh + 0.08))
    bl.assign(top, frame_m)
    posts.append(top)
    mat = _material(bl, m)
    bl.rb_world(frames, substeps=40 if m in ("glass", "ice") else 24, iterations=20)
    kit.floor_col()
    pieces = []
    if m in ("glass", "ice"):
        # real impact fracture: radial + concentric cracks around where the ball hits
        import random
        rr = random.Random(hash((P["ramp_h"], shot["i"])) & 0xffff)
        impact = (rr.uniform(-0.07, 0.07), 0.16 - 0.034)
        thick, bond, hold = (0.008, 0.14, 0.3) if m == "glass" else (0.04, 0.35, 0.5)
        pieces, intact = bl.shatter_pane(m, X, W - 0.014, Hh - 0.012, 0.034, thick, impact, mat, seed=rr.randint(0, 10 ** 6),
                                 density=2500 if m == "glass" else 917, bond=bond, hold=hold)
        for p in posts:
            bl.rb_add(p, "PASSIVE", "BOX")
    elif m == "steel":
        p = bl.box("plate", (0.03, W, Hh), (X, 0, Hh / 2 + 0.03))
        bl.assign(p, mat)
        bl.rb_add(p, "PASSIVE", "BOX", friction=.3, bounce=.4)
    else:
        nx, nz, thick, thr = {"wood": (6, 3, 0.03, 4.0),
                              "brick": (5, 10, 0.1, 25.0), "tiles": (8, 8, 0.02, 0.6), "foam": (5, 5, 0.12, 0.08)}[m]
        cw, ch = W / nx, Hh / nz
        proto = bl.box("cell", (thick, cw * 0.985, ch * 0.985), (0, 0, -9), bevel=min(0.003, thick * 0.2))
        bl.assign(proto, mat)
        dens = {"wood": 600, "brick": 1900, "tiles": 2000, "foam": 30}[m]
        bl.rb_add(proto, "ACTIVE", "BOX", mass=max(0.02, dens * thick * cw * ch), friction=.5, bounce=.1, margin=0.0005)
        for i in range(nx):
            for k in range(nz):
                off = (cw / 2 if (m == "brick" and k % 2) else 0)
                y = (i - (nx - 1) / 2) * cw + off
                if abs(y) > W / 2:
                    continue
                loc = (X, y, 0.03 + ch / 2 + k * ch)
                o = proto if not pieces else bl.rb_clone(proto, f"c{i}_{k}", loc)
                if o is proto:
                    o.location = loc
                pieces.append(o)
        anchor = bl.box("anchor", (0.04, W + 0.1, Hh + 0.1), (X + 0.06, 0, Hh / 2))
        anchor.hide_render = True
        bl.rb_add(anchor, "PASSIVE", "BOX")
        anchor.rigid_body.collision_collections[0] = False
        anchor.rigid_body.collision_collections[19] = True
        bpy.ops.object.select_all(action="DESELECT")
        for o in pieces:
            o.select_set(True)
        anchor.select_set(True)
        bpy.context.view_layer.objects.active = anchor
        bpy.ops.rigidbody.connect(con_type="FIXED", pivot_type="CENTER", connection_pattern="SELECTED_TO_ACTIVE")
        for o in bpy.context.scene.objects:
            c = o.rigid_body_constraint
            if c and c.type == "FIXED":
                c.use_breaking = True
                c.breaking_threshold = thr
        for p in posts:
            bl.rb_add(p, "PASSIVE", "BOX")
    rp, (xt, zt), _ = kit.ramp(width=0.6, height=P["ramp_h"], length=1.3, x0=-0.1)
    bl.assign(rp, bl.material("rp", pal["bg"], "plastic", rough=.4))
    br = 0.16
    ball = kit.sphere(br, kit.on_ramp((xt, zt), -0.1, P["ramp_h"], br))
    bl.assign(ball, bl.textured("ball", P["ball"]))
    bl.rb_add(rp, "PASSIVE", "MESH", friction=.3)
    bl.rb_add(ball, "ACTIVE", "SPHERE", mass=9.0, friction=.3, bounce=.2)
    kit.cam((-1.9, -2.6, 1.3), (0.55, 0, 0.5), lens=36)
    snd = {"glass": "glass", "ice": "glass", "wood": "wood", "brick": "crack", "foam": "thud", "steel": "metal", "tiles": "glass"}[m]
    info = {"track": [ball] + pieces[:60], "sound": snd, "threshold": 0.9, "max_per_frame": 8, "events": []}
    if m in ("glass", "ice"):
        info["post_bake"] = lambda recs, f0: bl.swap_on_break(intact, pieces, recs, f0)
    return info
