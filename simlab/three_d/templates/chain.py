"""5 vs 100 links: a bead chain hung between two posts; one end lets go
(rigid bodies joined by ball joints)."""
NAME = "chain"
STAGE_FRAMES = 100


def sample_params(rng):
    from simlab.three_d import kit
    sets = [[5, 10, 25, 50, 100], [4, 8, 16, 40, 80], [6, 12, 30, 60, 120]]
    return {"links": sets[int(rng.integers(len(sets)))], "pal": kit.pal_param(rng), "span": float(rng.uniform(1.4, 1.9)),
            "bead": str(rng.choice(["gold", "chrome", "glossy"])), "sag": float(rng.uniform(0.05, 0.25))}


def plan(P):
    return [{"frames": STAGE_FRAMES, "label": f"{n} links", "sub": "", "n": n, "i": i} for i, n in enumerate(P["links"])]


def facts(P):
    return {"stages": [s["label"] for s in plan(P)], "topic": "chain"}


def build(P, shot, quality):
    import math
    import bpy
    from simlab.three_d import bl, kit
    pal = kit.setup(P, shot, quality)
    frames = shot["frames"]
    bl.rb_world(frames, substeps=40, iterations=40)
    kit.floor_col()
    n = shot["n"]
    span = P["span"]
    z0 = 1.7
    L = span * (1 + P["sag"])           # chain length
    seg = L / n
    r = min(0.05, max(0.012, seg * 0.48))
    pm = bl.material("post", "#2b2b30", "metal", rough=.35)
    posts = []
    for x in (-span / 2, span / 2):
        p = bl.box("post", (0.05, 0.05, z0 + 0.05), (x, 0, (z0 + 0.05) / 2))
        bl.assign(p, pm)
        bl.rb_add(p, "PASSIVE", "BOX")
        posts.append(p)
    # initial shape: a straight line at the top (it falls into its catenary, then one end lets go)
    # lay the chain out as a hanging parabola whose arc length is the chain length (real slack)
    def arc(dp):
        xs = [-span / 2 + span * i / 400 for i in range(401)]
        zs = [z0 - dp * (1 - (2 * x / span) ** 2) for x in xs]
        return xs, zs, sum(math.hypot(xs[i + 1] - xs[i], zs[i + 1] - zs[i]) for i in range(400))
    lo, hi = 0.0, L
    for _ in range(50):
        mid = (lo + hi) / 2
        if arc(mid)[2] < L:
            lo = mid
        else:
            hi = mid
    xs, zs, _ = arc(lo)
    cum = [0.0]
    for i in range(400):
        cum.append(cum[-1] + math.hypot(xs[i + 1] - xs[i], zs[i + 1] - zs[i]))
    pts = []
    for k in range(n + 1):
        target = cum[-1] * k / n
        j = min(399, max(0, next(i for i in range(401) if cum[i] >= target) - 1))
        f = (target - cum[j]) / max(1e-9, cum[j + 1] - cum[j])
        pts.append((xs[j] + (xs[j + 1] - xs[j]) * f, 0.0, zs[j] + (zs[j + 1] - zs[j]) * f))
    beads = []
    bm = bl.textured("bead", P["bead"]) if P["bead"] != "glossy" else kit.mat_for(pal, shot["i"], "glossy", "bead")
    for k in range(n + 1):
        b = kit.sphere(r, pts[k], f"bead{k}", seg=16)
        bl.assign(b, bm)
        bl.rb_add(b, "ACTIVE", "SPHERE", mass=0.05, friction=.4, bounce=.1, damping=(0.1, 0.2))
        b.rigid_body.collision_collections[0] = False      # beads don't collide with each other
        b.rigid_body.collision_collections[1] = True
        beads.append(b)

    def joint(a, b, loc, name):
        bpy.ops.object.empty_add(location=loc)
        e = bpy.context.active_object
        e.name = name
        bpy.ops.rigidbody.constraint_add(type="POINT")
        e.rigid_body_constraint.object1 = a
        e.rigid_body_constraint.object2 = b
        return e

    for k in range(n):
        a, b = beads[k], beads[k + 1]
        joint(a, b, ((a.location.x + b.location.x) / 2, 0, (a.location.z + b.location.z) / 2), f"j{k}")
    ends = [joint(posts[0], beads[0], beads[0].location.copy(), "endL"), joint(posts[1], beads[-1], beads[-1].location.copy(), "endR")]
    rel = ends[1].rigid_body_constraint
    rel.enabled = True
    rel.keyframe_insert("enabled", frame=1)
    rel.keyframe_insert("enabled", frame=44)
    rel.enabled = False
    rel.keyframe_insert("enabled", frame=45)
    # floor must collide with beads
    for o in bpy.context.scene.rigidbody_world.collection.objects:
        if o.rigid_body.type == "PASSIVE":
            o.rigid_body.collision_collections[1] = True
    kit.frame(-span / 2 - 0.2, span / 2 + 0.2, 0.0, z0 + 0.1, lens=40)
    return {"track": beads[::max(1, n // 20)], "sound": "metal", "threshold": 1.2, "max_per_frame": 4, "impact_gain": 0.3,
            "events": [{"t": 44 / 30, "kind": "tick", "intensity": .6}]}
