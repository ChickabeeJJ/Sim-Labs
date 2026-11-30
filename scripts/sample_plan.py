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
matrix = []
for idx, it in enumerate(items):
    it = dict(it, idx=idx)
    seed = int(it.get("seed", 1))
    if it["kind"] == "2d":
        matrix.append({"idx": idx, "kind": "2d", "template": it["template"], "seed": seed, "chunk": -1})
        Path(f"sjobs/{idx}.json").write_text(json.dumps(it))
        continue
    from simlab.three_d import assemble
    mod = assemble.load(it["template"])
    params = mod.sample_params(np.random.default_rng(seed))
    params.update(it.get("params", {}))
    job = {"kind": "3d", "template": it["template"], "seed": seed, "params": params,
           "quality": it.get("quality", "final"), "idx": idx}
    Path(f"sjobs/{idx}.json").write_text(json.dumps(job))
    for k in range(len(assemble.jobs(it["template"], params, chunk=45))):
        matrix.append({"idx": idx, "kind": "3d", "template": it["template"], "seed": seed, "chunk": k})
with open(os.environ.get("GITHUB_OUTPUT", "/dev/stdout"), "a") as f:
    f.write(f"matrix={json.dumps(matrix)}\n")
print(len(matrix), "matrix entries")
