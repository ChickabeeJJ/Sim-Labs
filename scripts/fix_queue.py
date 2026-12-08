"""One-off: make already-scheduled posts follow config's platform hours. Drops YouTube from
queued posts whose Singapore hour is not in youtube_local_hours (only when TikTok remains),
so the ~10/day YouTube upload allowance goes to the intended slots.
Usage: python scripts/fix_queue.py [--apply]"""
import datetime as dt
import json
import sys
from zoneinfo import ZoneInfo

from simlab.pipeline import zernio

CFG = json.load(open("config.json"))


def main(apply):
    tz = ZoneInfo(CFG["timezone"])
    st, res = zernio._req("GET", "/posts?status=scheduled&limit=100")
    posts = res.get("posts", res if isinstance(res, list) else [])
    for p in posts:
        pid = p.get("_id") or p.get("id")
        st, full = zernio._req("GET", f"/posts/{pid}")
        post = full.get("post", full)
        when = dt.datetime.fromisoformat(post["scheduledFor"].replace("Z", "+00:00")).astimezone(tz)
        slot_h = (when + dt.timedelta(minutes=10)).hour          # jitter can land at :5x
        plats = []
        for e in post.get("platforms", []):
            acc = e.get("accountId")
            acc = acc.get("_id") if isinstance(acc, dict) else acc
            ne = {"platform": e["platform"], "accountId": acc}
            for k in ("platformSpecificData", "customContent"):
                if e.get(k):
                    ne[k] = e[k]
            plats.append(ne)
        names = [e["platform"] for e in plats]
        drop = "youtube" in names and "tiktok" in names and slot_h not in CFG["youtube_local_hours"]
        print(pid, when.strftime("%m-%d %H:%M"), names, "-> drop youtube" if drop else "")
        if drop and apply:
            keep = [e for e in plats if e["platform"] != "youtube"]
            st, out = zernio._req("PUT", f"/posts/{pid}", {"platforms": keep})
            print("  ->", st, json.dumps(out)[:160])


if __name__ == "__main__":
    main("--apply" in sys.argv)
