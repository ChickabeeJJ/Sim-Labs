"""Bring already-queued daily guess videos in line with config.json (title, caption, platforms) and
re-render them so the on-screen text matches the current renderer. Same post id and post time.
Usage: python scripts/update_guess_queue.py [--apply]   (dry run without --apply)"""
import base64
import datetime as dt
import subprocess
import sys

from simlab.guess_image import job
from simlab.pipeline import zernio

LEAD = dt.timedelta(minutes=15)      # leave a post alone when it is this close to going out


def get(pid):
    p = zernio._req("GET", f"/posts/{pid}")[1]
    return p.get("post", p)


def editable(post):
    when = dt.datetime.fromisoformat(post["scheduledFor"].replace("Z", "+00:00"))
    return post.get("status") == "scheduled" and when - dt.datetime.now(dt.timezone.utc) > LEAD


def describe(post):
    yt = [e for e in post.get("platforms", []) if e["platform"] == "youtube"]
    return (post.get("status"), post.get("scheduledFor"), [e["platform"] for e in post.get("platforms", [])],
            (yt[0].get("platformSpecificData") or {}).get("title") if yt else None,
            (post.get("mediaItems") or [{}])[0].get("url", "")[-50:])


def main(apply):
    want = job.GCFG.get("platforms", ["youtube"])
    todo = []
    for rec in job.load_state()["posts"]:
        if job.day_time(rec["day"]) < dt.datetime.now(job.TZ):
            continue
        post = get(rec["post_id"])
        print("day", rec["day"], "before", describe(post))
        if editable(post):
            todo.append(rec)
    if not apply:
        return
    for rec in todo:                 # text and platforms first: quick, and covers every queued day
        post = get(rec["post_id"])
        plats = []
        for e in post["platforms"]:
            if e["platform"] not in want:
                continue
            acc = e.get("accountId")
            ne = {"platform": e["platform"], "accountId": acc.get("_id") if isinstance(acc, dict) else acc}
            psd = dict(e.get("platformSpecificData") or {})
            if e["platform"] == "youtube":
                psd["title"] = job.title(rec["day"])[:100]
            if psd:
                ne["platformSpecificData"] = psd
            if e.get("customContent"):
                ne["customContent"] = job.caption()
            plats.append(ne)
        if not plats:
            raise SystemExit(f"day {rec['day']}: no platform would be left")
        zernio._req("PUT", f"/posts/{rec['post_id']}", {"content": job.caption(), "platforms": plats})
    from simlab.guess_image import render
    for i, rec in enumerate(todo):
        mp4, info = render.render(rec["pokemon_id"], rec["day"], "out/guess")
        if i == 0:                   # small preview in the log, for checking by eye
            subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-i", mp4, "-vf",
                            "select='eq(n,240)+eq(n,705)',scale=300:-1,tile=2x1", "-frames:v", "1", "-q:v", "6",
                            "out/guess/p.jpg"], check=False)
            try:
                print("PREVIEW:" + base64.b64encode(open("out/guess/p.jpg", "rb").read()).decode())
            except OSError as e:
                print("no preview", e)
        url = zernio.upload(mp4, "video/mp4")
        if not editable(get(rec["post_id"])):
            print("day", rec["day"], "too close to post time, video not swapped")
            continue
        zernio._req("PUT", f"/posts/{rec['post_id']}", {"mediaItems": [{"type": "video", "url": url}]})
        print("day", rec["day"], "new file", url[-50:])
        print("day", rec["day"], "after", describe(get(rec["post_id"])), flush=True)


if __name__ == "__main__":
    main("--apply" in sys.argv)
