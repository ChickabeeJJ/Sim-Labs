"""One-off catch-up: videos from the last 2 days that went to TikTok only (old queue during
the schedule switch) are scheduled on YouTube too, spaced 45 min apart starting 30 min from now.
Usage: python scripts/catchup_youtube.py [--apply]"""
import datetime as dt
import random
import sys
from zoneinfo import ZoneInfo

from simlab.pipeline import produce, titles, zernio

CFG = produce.CFG


def main(apply):
    tz = ZoneInfo(CFG["timezone"])
    now = dt.datetime.now(tz)
    todo = []
    for kind in ("2d", "3d"):
        for p in produce.load_state(kind)["posts"]:
            when = dt.datetime.fromisoformat(p["when"])
            if p.get("tiktok") and p.get("youtube") is False and p.get("post_id") \
                    and now - dt.timedelta(days=2) < when < now and not p.get("yt_catchup"):
                todo.append((when, kind, p))
    todo.sort(key=lambda x: x[0])
    for i, (when, kind, p) in enumerate(todo):
        s, res = zernio._req("GET", f"/posts/{p['post_id']}")
        post = res.get("post", res)
        items = post.get("mediaItems") or []
        url = items[0].get("url") if items else None
        thumb = items[0].get("thumbnail") if items else None
        kw, spec, fam = titles._meta(p["template"])
        rng = random.Random(p["post_id"])
        title = titles._short_title(p["title"])
        desc = (f"{title}{'' if title[-1] in '?!.' else '.'} Real physics, simulated frame by frame.\n"
                f"{rng.choice(titles.CTA[fam])}\n\n{kw[0].upper() + kw[1:]} - a new physics simulation every few hours."
                f"\n\n{' '.join(spec[:2] + titles.CORE_TAGS[:2] + ['#shorts'])}")
        at = (now + dt.timedelta(minutes=30 + 45 * i)).replace(second=0, microsecond=0)
        print(kind, p["when"][:16], p["template"], "->", at.strftime("%H:%M"), "|", title, "| media:", bool(url))
        if apply and url:
            r = zernio.schedule_post(slot_key=f"catchup-{p['post_id']}", when_local_iso=at.strftime("%Y-%m-%dT%H:%M:%S"),
                                     timezone=CFG["timezone"], video_url=url, thumb_url=thumb,
                                     youtube={"title": title, "description": desc}, tiktok=None, cfg=CFG)
            print("   ->", r)
            p["yt_catchup"] = r.get("post_id")
    if apply:
        for kind in ("2d", "3d"):
            st = produce.load_state(kind)
            ids = {p["post_id"]: p for _, k, p in todo if k == kind}
            for q in st["posts"]:
                if q.get("post_id") in ids:
                    q["yt_catchup"] = ids[q["post_id"]].get("yt_catchup")
            produce.save_state(kind, st)


if __name__ == "__main__":
    main("--apply" in sys.argv)
