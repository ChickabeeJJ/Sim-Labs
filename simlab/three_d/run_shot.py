"""Blender entry point.

Modes
  sim     build the shot, simulate it ONCE, bake everything (rigid bodies -> per-frame
          keyframes, cloth/particles -> disk caches), extract sound events, save shot.blend
  render  open a baked shot.blend and render a frame range (identical across machines)
  direct  build + render in one go (procedural shots with no physics, e.g. dragon)
"""
import argparse
import importlib
import json
import os
import sys
import time
import traceback

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
sys.path.insert(0, ROOT)

import bpy  # noqa: E402


def sim(a):
    from simlab.three_d import bl
    mod = importlib.import_module(f"simlab.three_d.templates.{a.template}")
    P = json.load(open(a.params))
    shot = mod.plan(P)[a.shot]
    os.makedirs(a.out, exist_ok=True)
    n = shot["frames"]
    log = {"template": a.template, "shot": a.shot, "mode": "sim"}
    t0 = time.time()
    info = mod.build(P, shot, a.quality)
    log["build_s"] = round(time.time() - t0, 1)
    fps = bpy.context.scene.render.fps
    blend = os.path.abspath(os.path.join(a.out, "shot.blend"))
    bpy.ops.wm.save_as_mainfile(filepath=blend)          # disk caches need a saved file
    bl.use_disk_caches()
    if hasattr(bl, "bake_fluids"):
        bl.bake_fluids()
    t1 = time.time()
    try:
        bpy.ops.ptcache.bake_all(bake=True)
        log["baked"] = True
    except Exception as e:
        log["bake_error"] = repr(e)[:300]
    rb = bpy.context.scene.rigidbody_world
    rb_objs = list(rb.collection.objects) if (rb and rb.collection) else []
    rb_objs = [o for o in rb_objs if o.rigid_body and o.rigid_body.type == "ACTIVE"]
    tr = bl.Tracker(info.get("track") or [], info.get("sound") or "thud", fps=fps,
                    threshold=info.get("threshold", 1.2), deform=info.get("deform", False),
                    max_per_frame=info.get("max_per_frame", 6))
    tr.run(1, n, record=rb_objs)
    log["sim_s"] = round(time.time() - t1, 1)
    events = []
    if info.get("track"):
        for e in tr.events:  # physics impacts sit under the soundtrack, not on top of it
            e["gain"] = info.get("impact_gain", 0.45) * e.get("gain", 1.0)
        events += tr.events
    events += info.get("events", [])
    json.dump(events, open(os.path.join(a.out, "events_0001.json"), "w"))
    if rb_objs:
        t2 = time.time()
        bl.bake_transforms(tr.records, 1)
        log["keyframe_s"] = round(time.time() - t2, 1)
    if info.get("post_bake"):                         # e.g. swap an intact pane for its shards
        log["post_bake"] = info["post_bake"](tr.records, 1)
    bpy.context.scene.frame_set(1)
    bpy.ops.wm.save_as_mainfile(filepath=blend)
    json.dump(log, open(os.path.join(a.out, "log_sim.json"), "w"))
    print("SHOT_DONE", json.dumps(log))


def render(a):
    from simlab.three_d import bl
    f0, f1 = [int(x) for x in a.range.split("-")]
    os.makedirs(a.out, exist_ok=True)
    t0 = time.time()
    bl.render_frames(a.out, f0, f1)
    log = {"mode": "render", "range": [f0, f1], "render_s": round(time.time() - t0, 1)}
    log["per_frame_s"] = round(log["render_s"] / max(1, f1 - f0 + 1), 2)
    json.dump(log, open(os.path.join(a.out, f"log_{f0:04d}.json"), "w"))
    print("SHOT_DONE", json.dumps(log))


def direct(a):
    from simlab.three_d import bl
    mod = importlib.import_module(f"simlab.three_d.templates.{a.template}")
    P = json.load(open(a.params))
    shot = mod.plan(P)[a.shot]
    os.makedirs(a.out, exist_ok=True)
    f0, f1 = [int(x) for x in a.range.split("-")] if a.range else (1, shot["frames"])
    info = mod.build(P, shot, a.quality)
    if f0 == 1:
        json.dump(info.get("events", []), open(os.path.join(a.out, "events_0001.json"), "w"))
    t0 = time.time()
    bl.render_frames(a.out, f0, f1)
    log = {"mode": "direct", "range": [f0, f1], "render_s": round(time.time() - t0, 1)}
    log["per_frame_s"] = round(log["render_s"] / max(1, f1 - f0 + 1), 2)
    json.dump(log, open(os.path.join(a.out, f"log_{f0:04d}.json"), "w"))
    print("SHOT_DONE", json.dumps(log))


def main():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    ap = argparse.ArgumentParser()
    ap.add_argument("--mode", default="direct", choices=["sim", "render", "direct"])
    ap.add_argument("--template")
    ap.add_argument("--params")
    ap.add_argument("--shot", type=int, default=0)
    ap.add_argument("--range", default="")
    ap.add_argument("--out", required=True)
    ap.add_argument("--quality", default="final")
    a = ap.parse_args(argv)
    {"sim": sim, "render": render, "direct": direct}[a.mode](a)


try:
    main()
except Exception:
    traceback.print_exc()
    sys.exit(1)
