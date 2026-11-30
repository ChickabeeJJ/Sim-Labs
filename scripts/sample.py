"""Render one review sample (used by the samples workflow)."""
import glob
import json
import os
import shutil
import subprocess
import sys
import traceback
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import numpy as np  # noqa: E402

from simlab.common import video  # noqa: E402
from simlab.pipeline import titles  # noqa: E402

item = json.loads(sys.argv[1])
D = Path(sys.argv[2])
D.mkdir(parents=True, exist_ok=True)
seed = int(item.get("seed", 1))
name = item["template"]
status = {"item": item}
try:
    if item["kind"] == "2d":
        from simlab.two_d import base
        params, s2, facts = base.pick(name, seed)
        params.update(item.get("params", {}))
        meta = base.render(name, params, D, s2)
    else:
        from simlab.three_d import assemble
        mod = assemble.load(name)
        params = mod.sample_params(np.random.default_rng(seed))
        params.update(item.get("params", {}))
        work = Path("work") / name
        try:
            assemble.run_local(name, params, work, blender=os.path.expanduser("~/blender/blender"),
                               quality=item.get("quality", "final"), chunk=100000)
        finally:
            for f in glob.glob(str(work / "job*.log")) + glob.glob(str(work / "shot*" / "log_*.json")):
                shutil.copy(f, D / (Path(f).parent.name + "_" + Path(f).name))
        meta = assemble.assemble(name, params, work, D, seed=seed)
    video.contact_sheet(D / "video.mp4", D / "sheet.png", n=12, cols=6, width=240)
    t = titles.make(name, meta["facts"], [], seed)
    (D / "title.json").write_text(json.dumps(t, indent=1))
    size = (D / "video.mp4").stat().st_size
    if size > 90e6:
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(D / "video.mp4"), "-c:v", "libx264", "-crf", "26",
                        "-c:a", "copy", str(D / "video_small.mp4")], check=True)
        (D / "video.mp4").unlink()
    status.update(ok=True, facts=meta["facts"], title=t["title"], title_source=t["source"])
except Exception:
    status.update(ok=False, error=traceback.format_exc()[-4000:])
    print(status["error"])
(D / "status.json").write_text(json.dumps(status, indent=1, default=str))
if not status.get("ok"):
    sys.exit(1)
