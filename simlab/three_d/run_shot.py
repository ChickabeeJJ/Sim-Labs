"""Blender entry point: build one shot, simulate, extract sound events, render.

blender -b --factory-startup -P simlab/three_d/run_shot.py -- \
    --template cuts --params params.json --shot 0 --range 1-135 --out out/shot0 [--quality preview]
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


def main():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    ap = argparse.ArgumentParser()
    ap.add_argument("--template", required=True)
    ap.add_argument("--params", required=True)
    ap.add_argument("--shot", type=int, default=0)
    ap.add_argument("--range", default="")
    ap.add_argument("--out", required=True)
    ap.add_argument("--quality", default="final")
    a = ap.parse_args(argv)

    from simlab.three_d import bl
    mod = importlib.import_module(f"simlab.three_d.templates.{a.template}")
    P = json.load(open(a.params))
    shot = mod.plan(P)[a.shot]
    os.makedirs(a.out, exist_ok=True)
    f0, f1 = 1, shot["frames"]
    if a.range:
        f0, f1 = [int(x) for x in a.range.split("-")]
        f1 = min(f1, shot["frames"])
    log = {"template": a.template, "shot": a.shot, "range": [f0, f1]}
    t0 = time.time()
    info = mod.build(P, shot, a.quality)
    log["build_s"] = round(time.time() - t0, 1)

    fps = bpy.context.scene.render.fps
    events = []
    if info.get("track"):
        t1 = time.time()
        try:
            bpy.ops.ptcache.bake_all(bake=True)
            log["baked"] = True
        except Exception as e:  # stepping below still fills the caches
            log["bake_error"] = repr(e)
        tr = bl.Tracker(info["track"], info["sound"], fps=fps, threshold=info.get("threshold", 1.2),
                        deform=info.get("deform", False), max_per_frame=info.get("max_per_frame", 6))
        tr.run(1, f1)
        for e in tr.events:  # physics impacts sit under the soundtrack, not on top of it
            e["gain"] = info.get("impact_gain", 0.45)
        events += tr.events
        log["sim_s"] = round(time.time() - t1, 1)
    lo, hi = (f0 - 1) / fps, f1 / fps
    events += info.get("events", [])
    events = [e for e in events if lo <= e["t"] < hi]
    json.dump(events, open(os.path.join(a.out, f"events_{f0:04d}.json"), "w"))

    t2 = time.time()
    bl.render_frames(a.out, f0, f1)
    log["render_s"] = round(time.time() - t2, 1)
    log["per_frame_s"] = round(log["render_s"] / max(1, f1 - f0 + 1), 2)
    json.dump(log, open(os.path.join(a.out, f"log_{f0:04d}.json"), "w"))
    print("SHOT_DONE", json.dumps(log))


try:
    main()
except Exception:
    traceback.print_exc()
    sys.exit(1)
