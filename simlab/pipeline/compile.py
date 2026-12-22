"""Weekly long-form compilation: every video posted in the last 7 days, back to back, as one
16:9 YouTube video numbered "Compilation #N", with chapters, a title card and a thumbnail.

    python -m simlab.pipeline.compile due            # prints 1 if this week's compilation is due
    python -m simlab.pipeline.compile missed         # prints the week key if a publish time passed with no video
    python -m simlab.pipeline.compile check          # retries the last compilation if YouTube upload failed
    python -m simlab.pipeline.compile build --out comp
    python -m simlab.pipeline.compile publish --out comp
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import subprocess
import urllib.request
from pathlib import Path
from zoneinfo import ZoneInfo

from simlab.pipeline import produce, zernio

CFG = produce.CFG
STATE = produce.STATE / "compilations.json"
FONT = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
W, H, FPS = 1920, 1080, 30


def _state():
    return json.loads(STATE.read_text()) if STATE.exists() else {"count": 0, "done": []}


def _week_key(now):
    """The ISO week a compilation belongs to (the week that ends on publish day)."""
    y, w, _ = now.isocalendar()
    return f"{y}-W{w:02d}"


def _publish_time(now):
    """Next publish moment: config compilation.weekday/hour in compilation.tz (default Sunday
    00:00 UTC, which is Saturday evening in the Americas and Sunday morning in Asia/Europe)."""
    c = CFG.get("compilation", {})
    wd, hr = c.get("weekday", 6), c.get("hour", 0)
    tzc = ZoneInfo(c.get("tz", "UTC"))
    n = now.astimezone(tzc)
    d = n + dt.timedelta(days=(wd - n.weekday()) % 7)
    t = d.replace(hour=hr, minute=0, second=0, microsecond=0)
    t = t if t > n + dt.timedelta(minutes=50) else t + dt.timedelta(days=7)
    return t.astimezone(ZoneInfo(CFG["timezone"]))


def due(now=None):
    tz = ZoneInfo(CFG["timezone"])
    now = now or dt.datetime.now(tz)
    when = _publish_time(now)
    # build within the 30 hours before publish time, once per week
    return (when - now) <= dt.timedelta(hours=30) and _week_key(when) not in _state()["done"]


def missed(now=None):
    """The week key of a compilation whose publish time passed in the last 3 days without one
    being scheduled (e.g. the build run failed or GitHub never started it), else None. Without
    this a missed week was skipped for good, because due() only looks at the next publish time."""
    tz = ZoneInfo(CFG["timezone"])
    now = now or dt.datetime.now(tz)
    last = _publish_time(now) - dt.timedelta(days=7)
    if now - last > dt.timedelta(days=3) or now < last:
        return None
    key = _week_key(last)
    st = _state()
    if key in st["done"]:
        return None
    # a catch-up already covered it
    for p in st.get("posts", []):
        if p.get("covers_week") == key or p.get("week") == key and not str(p.get("key", "")).startswith("catchup"):
            return None
    return key


def check_last(now=None):
    """After a compilation's publish time, make sure YouTube actually got it: if Zernio reports
    the post as failed, retry it once (only the failed platform runs again)."""
    tz = ZoneInfo(CFG["timezone"])
    now = now or dt.datetime.now(tz)
    st = _state()
    changed = False
    for p in st.get("posts", [])[-3:]:
        try:
            when = dt.datetime.fromisoformat(p["when"])
        except Exception:
            continue
        if not p.get("post_id") or p.get("retried") or not (dt.timedelta(minutes=30) < now - when < dt.timedelta(days=3)):
            continue
        try:
            _, res = zernio._req("GET", f"/posts/{p['post_id']}")
        except Exception as e:
            print("could not read compilation post:", repr(e)[:200])
            continue
        status = (res.get("post", res) or {}).get("status")
        p["status"] = status
        changed = True
        print(f"compilation #{p.get('n')}: {status}")
        if status in ("failed", "partial"):
            try:
                _, r2 = zernio._req("POST", f"/posts/{p['post_id']}/retry", {})
                p["retried"] = now.isoformat(timespec="seconds")
                p["status"] = (r2.get("post", r2) or {}).get("status")
                print("retried:", p["status"])
            except Exception as e:
                print("retry failed:", repr(e)[:300])
    if changed:
        STATE.write_text(json.dumps(st, indent=1))


def clips_for_week(end):
    """This week's posted clips, best first: one per template (the most-viewed one), ranked by
    views across YouTube + TikTok. Starts where the previous compilation ended, so nothing repeats."""
    start = end - dt.timedelta(days=7)
    prev = [dt.datetime.fromisoformat(p["clips_until"]) for p in _state().get("posts", []) if p.get("clips_until")]
    if prev:
        start = max(start, max(prev))
    posts = []
    for k in ("2d", "3d"):
        for p in produce.load_state(k)["posts"]:
            if not p.get("post_id"):
                continue
            w = dt.datetime.fromisoformat(p["when"])
            if start <= w < end:
                posts.append(dict(p, kind=k))
    try:
        stats = zernio.post_analytics((start - dt.timedelta(days=1)).strftime("%Y-%m-%d"))
    except Exception as e:
        print("analytics unavailable:", repr(e)[:160])
        stats = {}
    for p in posts:
        p["views"] = sum(stats.get(i, {}).get("views", 0) for i in (p.get("post_id"), p.get("tt_post_id")) if i)
    best = {}
    retired = set(json.load(open("config.json")).get("retired_templates", []))
    for p in posts:
        if p["template"] in retired:            # scrapped by the owner: never in a compilation
            continue
        if p["template"] not in best or p["views"] > best[p["template"]]["views"]:
            best[p["template"]] = p
    return sorted(best.values(), key=lambda p: -p["views"])


def _order(picked):
    """Strongest clip first (the hook), then alternate 2D / 3D, and save the 2nd best for last."""
    if len(picked) < 3:
        return picked
    first, last, rest = picked[0], picked[1], picked[2:]
    a = [p for p in rest if p["kind"] == "2d"]
    b = [p for p in rest if p["kind"] == "3d"]
    mid = []
    want = "3d" if first["kind"] == "2d" else "2d"
    while a or b:
        src = (b if want == "3d" else a) or a or b
        mid.append(src.pop(0))
        want = "2d" if want == "3d" else "3d"
    return [first] + mid + [last]


def _fetch(p, dest):
    """Clip bytes: the GitHub release copy, else the media URL kept by Zernio."""
    if p.get("asset"):
        r = subprocess.run(["gh", "release", "download", "clips", "-p", p["asset"], "-O", str(dest), "--clobber"],
                           capture_output=True)
        if r.returncode == 0 and dest.exists():
            return True
    url = p.get("video_url")
    if not url and p.get("post_id"):
        try:
            _, res = zernio._req("GET", f"/posts/{p['post_id']}")
            post = res.get("post", res)
            items = post.get("mediaItems") or []
            url = items[0].get("url") if items else None
        except Exception as e:
            print("zernio lookup failed:", repr(e)[:160])
    if not url:
        return False
    try:
        with urllib.request.urlopen(url, timeout=120) as r:
            dest.write_bytes(r.read())
        return dest.stat().st_size > 10000
    except Exception as e:
        print("download failed:", repr(e)[:160])
        return False


def _esc(t):
    return t.replace("\\", "\\\\").replace(":", "\\:").replace("'", "’").replace("%", "\\%")


def _ff(args):
    subprocess.run(["ffmpeg", "-loglevel", "error", "-y"] + args, check=True)


def _segment(src, dst, label):
    """Vertical clip -> 16:9: sharp clip centred over a blurred, darkened copy of itself,
    loudness-normalised, with a small '#n title' tag."""
    vf = (f"[0:v]split=2[a][b];"
          f"[a]scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H},boxblur=30:3,eq=brightness=-0.18[bg];"
          f"[b]scale=-2:{H}[fg];[bg][fg]overlay=(W-w)/2:0,fps={FPS},format=yuv420p,"
          f"drawtext=fontfile={FONT}:text='{_esc(label)}':x=60:y=60:fontsize=42:fontcolor=white:"
          f"box=1:boxcolor=black@0.45:boxborderw=18[v]")
    _ff(["-i", str(src), "-filter_complex", vf, "-map", "[v]", "-map", "0:a?",
         "-af", "loudnorm=I=-16:TP=-1.5:LRA=11,aresample=48000", "-ac", "2",
         "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-c:a", "aac", "-b:a", "160k", str(dst)])


def _still(src, at, dst):
    """One clean 960x540 frame (no label) composed like the segments, for the thumbnail."""
    vf = (f"[0:v]split=2[a][b];[a]scale=960:540:force_original_aspect_ratio=increase,crop=960:540,"
          f"boxblur=20:2,eq=brightness=-0.12[bg];[b]scale=-2:540[fg];[bg][fg]overlay=(W-w)/2:0")
    _ff(["-ss", str(at), "-i", str(src), "-filter_complex", vf, "-frames:v", "1", str(dst)])


def _card(dst, text, sub, secs=3):
    vf = (f"color=c=0x14151b:s={W}x{H}:d={secs}:r={FPS},format=yuv420p,"
          f"drawtext=fontfile={FONT}:text='{_esc(text)}':x=(w-tw)/2:y=h/2-110:fontsize=110:fontcolor=white,"
          f"drawtext=fontfile={FONT}:text='{_esc(sub)}':x=(w-tw)/2:y=h/2+40:fontsize=48:fontcolor=0x28c2ff")
    _ff(["-f", "lavfi", "-i", vf, "-f", "lavfi", "-i", f"anullsrc=r=48000:cl=stereo:d={secs}",
         "-shortest", "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-c:a", "aac", str(dst)])


def _dur(p):
    out = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(p)],
                         capture_output=True, text=True).stdout.strip()
    return float(out or 0)


def _ts(s):
    s = int(s)
    return f"{s // 3600}:{s % 3600 // 60:02d}:{s % 60:02d}" if s >= 3600 else f"{s // 60:02d}:{s % 60:02d}"


def build(out, now_mode=False, covers_week=None):
    tz = ZoneInfo(CFG["timezone"])
    now = dt.datetime.now(tz)
    when = (now + dt.timedelta(minutes=75)).replace(second=0, microsecond=0) if now_mode else _publish_time(now)
    cutoff = now if now_mode else when
    n = _state()["count"] + 1
    cap = CFG.get("compilation", {}).get("max_seconds", 570)
    out = Path(out)
    (out / "clips").mkdir(parents=True, exist_ok=True)
    ranked = clips_for_week(cutoff)
    # fetch the best clips until the video reaches ~9.5 min (8+ min keeps mid-roll ads possible later)
    got, total = [], 0.0
    for p in ranked:
        raw = out / "clips" / f"{len(got):03d}_{p['template']}.mp4"
        if not _fetch(p, raw):
            print("skip (no file):", p.get("title"))
            continue
        d = _dur(raw)
        if total + d > cap and len(got) >= 8:
            continue
        got.append(dict(p, raw=str(raw)))
        total += d
    got = _order(got)
    segs, chapters, t, used = [], [], 0.0, []
    # no intro card (owner, 15 Dec): the video opens straight on the strongest clip
    k = 0
    for p in got:
        k += 1
        seg = out / f"seg_{k:03d}.mp4"
        try:
            _segment(p["raw"], seg, f"#{k}  {p['title']}")
        except subprocess.CalledProcessError:
            print("skip (encode failed):", p.get("title"))
            k -= 1
            continue
        chapters.append(f"{'00:00' if k == 1 else _ts(t)} #{k} {p['title']}")
        used.append(p)
        segs.append(seg)
        t += _dur(seg)
    if k < 5:
        raise SystemExit(f"only {k} clips found: not enough for a compilation")
    outro = out / "seg_999.mp4"
    _card(outro, "New simulations every day", "Subscribe to SIM LABZ", 4)
    chapters.append(f"{_ts(t)} Outro")
    segs.append(outro)
    lst = out / "list.txt"
    lst.write_text("".join(f"file '{s.resolve()}'\n" for s in segs))
    _ff(["-f", "concat", "-safe", "0", "-i", str(lst), "-c", "copy", "-movflags", "+faststart", str(out / "video.mp4")])
    # thumbnail: 2x2 grid of the week's clips + big number
    pool = [p for p in used if p.get("kind") == "3d"] or used          # 3D renders make the best thumbnail
    picks = pool[:: max(1, len(pool) // 4)][:4]
    for i, p in enumerate(picks):
        _still(p["raw"], max(1.0, _dur(p["raw"]) * 0.6), out / f"th{i}.jpg")
    inputs = sum([["-i", str(out / f"th{i}.jpg")] for i in range(len(picks))], [])
    if len(picks) == 4:
        grid = "[0][1]hstack[t];[2][3]hstack[b];[t][b]vstack"
    else:
        grid = "[0]scale=1920:1080"
    _ff(inputs + ["-filter_complex", grid + f",drawtext=fontfile={FONT}:text='#{n}':x=(w-tw)/2:y=(h-th)/2:fontsize=340:"
                  f"fontcolor=white:borderw=14:bordercolor=black", "-frames:v", "1", str(out / "thumb.jpg")])
    title = f"The {k} Most Satisfying Physics Simulations This Week #{n}"
    desc = (f"Compilation #{n}: the {k} best physics simulations from this week in one video - rigid bodies, "
            f"soft bodies, liquids, glass and bouncing-ball experiments.\n\n" + "\n".join(chapters) +
            "\n\nNew short simulations every day on this channel.\n\n#physics #simulation #satisfying")
    meta = {"n": n, "week": _week_key(when), "when": when.isoformat(timespec="seconds"), "title": title,
            "description": desc, "clips": [p.get("post_id") for p in used], "duration": round(t, 1),
            "clips_until": cutoff.isoformat(timespec="seconds"), "key": f"catchup-{now:%Y%m%d}" if now_mode else _week_key(when)}
    if covers_week:
        meta["covers_week"] = covers_week
    (out / "meta.json").write_text(json.dumps(meta, indent=1))
    print(json.dumps({k2: meta[k2] for k2 in ("n", "week", "when", "title", "duration")}))
    return meta


def publish(out):
    out = Path(out)
    meta = json.loads((out / "meta.json").read_text())
    v = zernio.upload(str(out / "video.mp4"), "video/mp4")
    th = zernio.upload(str(out / "thumb.jpg"), "image/jpeg")
    res = zernio.schedule_post(slot_key=f"compilation-{meta.get('key', meta['week'])}", when_local_iso=meta["when"][:19],
                               timezone=CFG["timezone"], video_url=v, thumb_url=th,
                               youtube={"title": meta["title"][:100], "description": meta["description"][:4900]},
                               tiktok=None, cfg=CFG,
                               keywords=["physics simulation compilation", "satisfying physics simulations", "oddly satisfying",
                                         "satisfying video compilation", "3d animation", "blender simulation",
                                         "bouncing balls", "soft body simulation", "physics simulation", "sim labs"])
    st = _state()
    st["count"] = meta["n"]
    if not meta.get("key", "").startswith("catchup"):
        st["done"].append(meta["week"])
    if meta.get("covers_week") and meta["covers_week"] not in st["done"]:
        st["done"].append(meta["covers_week"])          # a missed week, made up now
    st.setdefault("posts", []).append(dict(meta, post_id=res["post_id"], status=res["raw_status"]))
    STATE.write_text(json.dumps(st, indent=1))
    print("scheduled compilation:", res)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["due", "missed", "check", "build", "publish"])
    ap.add_argument("--out", default="comp")
    ap.add_argument("--now", action="store_true", help="catch-up: build from everything since the last compilation, publish in ~75 min")
    ap.add_argument("--covers-week", help="with --now: the missed week this catch-up makes up for")
    a = ap.parse_args()
    if a.cmd == "due":
        print(1 if due() and CFG.get("posting_enabled") else 0)
    elif a.cmd == "missed":
        print((missed() or "") if CFG.get("posting_enabled") else "")
    elif a.cmd == "check":
        check_last()
    elif a.cmd == "build":
        build(a.out, now_mode=a.now, covers_week=a.covers_week)
    else:
        publish(a.out)


if __name__ == "__main__":
    main()
