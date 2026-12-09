"""One-off: after moving to 3 slots/day, cancel queued posts at hours that are no longer
slots (config post_slots_local) and drop them from the robot state.
Usage: python scripts/trim_queue.py [--apply]"""
import datetime as dt
import json
import sys
from zoneinfo import ZoneInfo

from simlab.pipeline import produce, zernio

CFG = produce.CFG


def main(apply):
    tz = ZoneInfo(CFG["timezone"])
    keep = set(CFG["post_slots_local"])
    now = dt.datetime.now(tz)
    for kind in ("2d", "3d"):
        st = produce.load_state(kind)
        kept = []
        for p in st["posts"]:
            slot = dt.datetime.fromisoformat(p["slot"])
            future = dt.datetime.fromisoformat(p["when"]) > now + dt.timedelta(minutes=20)
            if future and slot.hour not in keep and p.get("post_id"):
                print(kind, p["when"], p["template"], "-> cancel", p["post_id"])
                if apply:
                    s, r = zernio._req("DELETE", f"/posts/{p['post_id']}")
                    print("   ", s, json.dumps(r)[:120])
                    if s in (200, 204, 404):
                        continue
            kept.append(p)
        if apply:
            st["posts"] = kept
            produce.save_state(kind, st)


if __name__ == "__main__":
    main("--apply" in sys.argv)
