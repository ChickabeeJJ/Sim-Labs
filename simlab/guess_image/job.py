"""Daily guess-the-image series: one Pokémon a day at a fixed local hour.

Day N posts state/guess_image.json "order"[N-1] (all 1025 Pokémon, shuffled once,
no repeats) on config "guess_image.start_date" + N-1 at "guess_image.local_hour".
The YouTube title is "Guess the Pokémon #N". Every day that is posted is recorded in
state/guess_image.json, so a rerun never posts a day twice.

  python -m simlab.guess_image.job open                 -> number of days to schedule now
  python -m simlab.guess_image.job run [--dry-run] [--day N] [--out out/guess]
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import sys
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parents[2]
CFG = json.loads((ROOT / "config.json").read_text())
GCFG = CFG.get("guess_image", {})
STATE = ROOT / "state" / "guess_image.json"
TZ = ZoneInfo(GCFG.get("timezone", CFG.get("timezone", "Asia/Singapore")))
MIN_LEAD = dt.timedelta(minutes=25)   # never schedule closer to post time than this


def load_state():
    return json.loads(STATE.read_text())


def save_state(st):
    # keep the 1025-id order on one line so the file stays readable
    order = st.pop("order")
    txt = json.dumps(st, indent=1, ensure_ascii=False)
    st["order"] = order
    txt = txt[:-2] + ',\n "order": ' + json.dumps(order) + "\n}\n"
    json.loads(txt)  # sanity
    STATE.write_text(txt)


def day_time(day):
    start = dt.date.fromisoformat(GCFG["start_date"])
    d = start + dt.timedelta(days=day - 1)
    return dt.datetime(d.year, d.month, d.day, int(GCFG.get("local_hour", 18)),
                       int(GCFG.get("local_minute", 0)), tzinfo=TZ)


def open_days(now=None):
    """Days whose post time is inside the lookahead window and that are not posted yet."""
    if not GCFG.get("enabled", False) or not CFG.get("posting_enabled", True):
        return []
    now = now or dt.datetime.now(TZ)
    st = load_state()
    done = {p["day"] for p in st["posts"]}
    ahead = dt.timedelta(hours=float(GCFG.get("lookahead_hours", 30)))
    start = dt.date.fromisoformat(GCFG["start_date"])
    first = max(1, (now.date() - start).days)          # yesterday's index at most
    out = []
    for day in range(first, min(len(st["order"]), first + 4) + 1):
        t = day_time(day)
        if day not in done and now + MIN_LEAD <= t <= now + ahead:
            out.append(day)
    return out


def caption():
    return GCFG.get("caption", "Can you guess this Pokémon before the balls finish? \U0001F914 Comment your answer! "
                    "New one every day. #guessthepokemon #quiz #satisfying #shorts")


def title(day):
    return GCFG.get("title", "Guess the Pokémon #{day} \U0001F914").format(day=day)


def already_scheduled(zernio, ext_id):
    """True when Zernio already holds a post with this externalId (guards against duplicates)."""
    try:
        _, res = zernio._req("GET", f"/posts?externalId={ext_id}&limit=5")
        posts = res.get("posts", res if isinstance(res, list) else [])
        return [p for p in posts if p.get("externalId") == ext_id and p.get("status") not in ("cancelled", "failed")]
    except Exception as e:
        print("could not check existing posts:", repr(e)[:200])
        return []


def cmd_open(a):
    days = open_days()
    print(json.dumps({"open_days": days}))
    print(len(days))


def cmd_run(a):
    from simlab.guess_image import render
    st = load_state()
    days = [a.day] if a.day else open_days()
    if not days:
        print("nothing to schedule")
        return
    day = days[0]
    pid = st["order"][day - 1]
    when = day_time(day)
    print(f"day {day}: #{pid} at {when.isoformat()}")
    mp4, info = render.render(pid, day, a.out)
    meta = {"day": day, "pokemon_id": pid, "name": info["name"], "when": when.isoformat(),
            "title": title(day), "caption": caption(), "video": os.path.basename(mp4)}
    Path(a.out, "meta.json").write_text(json.dumps(meta, indent=1, ensure_ascii=False))
    # a few frames for checking (silhouette building, just before the reveal, reveal)
    import subprocess
    for t in (11, 17.3, 20.5):
        subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-ss", str(t), "-i", mp4, "-frames:v", "1",
                        "-vf", "scale=360:-1", str(Path(a.out, f"frame_{t}.png"))], check=False)
    if a.dry_run:
        print("dry run: rendered, not scheduled:", json.dumps(meta, ensure_ascii=False))
        return
    from simlab.pipeline import zernio
    ext = f"simlabz-day{day:04d}"
    if any(p["day"] == day for p in st["posts"]) or already_scheduled(zernio, ext):
        print(f"day {day} already scheduled, skipping")
        if not any(p["day"] == day for p in st["posts"]):
            st["posts"].append({"day": day, "date": when.date().isoformat(), "pokemon_id": pid, "name": info["name"],
                                "status": "scheduled", "by": "found-in-zernio"})
            save_state(st)
        return
    url = zernio.upload(mp4, "video/mp4")
    yt = CFG.get("youtube", {})
    body = {
        "content": caption(),
        "mediaItems": [{"type": "video", "url": url}],
        "platforms": [
            {"platform": "youtube", "accountId": CFG["accounts"]["youtube"],
             "platformSpecificData": {"title": title(day)[:100], "visibility": yt.get("visibility", "public"),
                                      "madeForKids": False, "categoryId": yt.get("categoryId", "28")}},
        ],
        "scheduledFor": when.isoformat(),
        "timezone": str(TZ),
        "externalId": ext,
    }
    if "tiktok" in GCFG.get("platforms", ["youtube"]):
        body["platforms"].append({"platform": "tiktok", "accountId": CFG["accounts"]["tiktok"]})
        body["tiktokSettings"] = {"privacyLevel": "PUBLIC_TO_EVERYONE", "allowComment": True, "allowDuet": True,
                                  "allowStitch": True, "commercialContentType": "none",
                                  "contentPreviewConfirmed": True, "expressConsentGiven": True}
    status, res = zernio._req("POST", "/posts", body, headers={"Idempotency-Key": f"simlabz-guess-image-day{day:04d}"})
    post = res.get("post", res)
    rec = {"day": day, "date": when.date().isoformat(), "pokemon_id": pid, "name": info["name"],
           "post_id": post.get("_id") or post.get("id"), "status": post.get("status"), "http": status,
           "by": "bot", "created": dt.datetime.utcnow().isoformat(timespec="seconds") + "Z"}
    st["posts"].append(rec)
    save_state(st)
    print("scheduled:", json.dumps(rec, ensure_ascii=False))


def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("open")
    p = sub.add_parser("run")
    p.add_argument("--dry-run", action="store_true")
    p.add_argument("--day", type=int)
    p.add_argument("--out", default="out/guess")
    a = ap.parse_args()
    {"open": cmd_open, "run": cmd_run}[a.cmd](a)


if __name__ == "__main__":
    main()
