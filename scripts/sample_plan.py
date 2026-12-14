"""Expand samples.json into a CI matrix: 2D items render whole; 3D items are
split into chunks (rendered in parallel, stitched by the publish job)."""
import json
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import numpy as np  # noqa: E402

items = json.load(open("samples.json"))
Path("sjobs").mkdir(exist_ok=True)
matrix, sims = [], []
for idx, it in enumerate(items):
    it = dict(it, idx=idx)
    seed = int(it.get("seed", 1))
    if it["kind"] == "2d":
        matrix.append({"idx": idx, "kind": "2d", "template": it["template"], "seed": seed, "chunk": -1, "shot": -1})
        Path(f"sjobs/{idx}.json").write_text(json.dumps(it))
        continue
    from simlab.three_d import assemble
    mod = assemble.load(it["template"])
    for k in range(30):                      # same rule as production: skip variations that fail quality
        params = mod.sample_params(np.random.default_rng(seed + k * 1_000_003))
        params.update(it.get("params", {}))
        if not hasattr(mod, "quality") or mod.quality(params):
            break
    job = {"kind": "3d", "template": it["template"], "seed": seed, "params": params,
           "quality": it.get("quality", "final"), "idx": idx, "chunk": int(it.get("chunk", 45))}
    Path(f"sjobs/{idx}.json").write_text(json.dumps(job))
    js = assemble.jobs(it["template"], params, chunk=int(it.get("chunk", 45)))
    if not assemble.is_direct(it["template"]):
        for sh in sorted({j["shot"] for j in js}):
            sims.append({"idx": idx, "shot": sh})
    for k, j in enumerate(js):
        matrix.append({"idx": idx, "kind": "3d", "template": it["template"], "seed": seed, "chunk": k, "shot": j["shot"]})
with open(os.environ.get("GITHUB_OUTPUT", "/dev/stdout"), "a") as f:
    f.write(f"matrix={json.dumps(matrix)}\n")
    f.write(f"sims={json.dumps(sims or [{'idx': -1, 'shot': -1}])}\n")
print(len(matrix), "render entries,", len(sims), "sims")
