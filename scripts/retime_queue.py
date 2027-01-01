"""One-off (1 Jan 2027): move already-queued posts to the new posting times in config.json.
Usage: python scripts/retime_queue.py [--apply]"""
import datetime as dt
import json
import sys

from simlab.guess_image import job
from simlab.pipeline import produce, zernio

MAP = {1: (1, 37), 6: (8, 11), 10: (11, 38), 15: (15, 22), 19: (18, 47)}      # old slot hour -> new time
FIRST = "2027-01-02T00:00:00+08:00"


def move(pid, when, apply):
    post = zernio._req("GET", f"/posts/{pid}")[1]
    post = post.get("post", post)
    print(pid, post.get("status"), [e["platform"] for e in post["platforms"]], post["scheduledFor"], "->", when.isoformat())
    if not apply or post.get("status") != "scheduled":
        return False
    zernio._req("PUT", f"/posts/{pid}", {"scheduledFor": when.strftime("%Y-%m-%dT%H:%M:%S"), "timezone": str(job.TZ)})
    back = zernio._req("GET", f"/posts/{pid}")[1]
    back = back.get("post", back)
    got = dt.datetime.fromisoformat(back["scheduledFor"].replace("Z", "+00:00"))
    print("   now", back.get("status"), back["scheduledFor"], "OK" if abs((got - when).total_seconds()) < 60 else "MISMATCH")
    return True


def main(apply):
    now = dt.datetime.now(job.TZ)
    since = dt.datetime.fromisoformat(produce.CFG["post_slots_since"])
    for kind in ("2d", "3d"):
        st = produce.load_state(kind)
        for p in st["posts"]:
            slot = dt.datetime.fromisoformat(p["slot"])
            if not (dt.datetime.fromisoformat(FIRST) <= slot < since):
                continue
            h, m = MAP[slot.hour]
            when = slot.replace(hour=h, minute=m)
            if when - now < dt.timedelta(minutes=20):
                continue
            done = [move(pid, when, apply) for pid in (p.get("post_id"), p.get("tt_post_id")) if pid]
            if any(done):
                p["when"] = when.isoformat()
        if apply:
            produce.save_state(kind, st)
    for p in job.load_state()["posts"]:
        when = job.day_time(p["day"])
        if when - now > dt.timedelta(minutes=20):
            move(p["post_id"], when, apply)


if __name__ == "__main__":
    main("--apply" in sys.argv)
