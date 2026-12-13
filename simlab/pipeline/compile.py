"""Weekly long-form compilation: the week's best videos back to back as one 16:9 YouTube video
numbered "Compilation #N", with a cold-open highlight montage, chapters and a thumbnail.

    python -m simlab.pipeline.compile due            # prints 1 if a compilation is due (or must be retried)
    python -m simlab.pipeline.compile build --out comp
    python -m simlab.pipeline.compile publish --out comp

Why it is capped: YouTube rejects uploads longer than 15 minutes from channels that are not
phone-verified, so the compilation is kept under `compilation.max_minutes` (default 14.5).
When per-video views are available (Zernio analytics) it is a countdown of the week's most
watched videos, ending on #1; otherwise a varied selection in posting order.
If YouTube/Zernio reports the scheduled compilation as failed, it is rebuilt and retried.
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import subprocess
import urllib.parse
import urllib.request
from pathlib import Path
from zoneinfo import ZoneInfo

from simlab.pipeline import produce, zernio

CFG = produce.CFG
STATE = produce.STATE / "compilations.json"
FONT = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
W, H, FPS = 1920, 1080, 30
YT_UNVERIFIED_LIMIT_S = 15 * 60
INTRO_CLIPS, INTRO_EACH = 5, 1.2      # cold open: 5 x 1.2 s of the best moments
OUTRO_S = 4
MAX_RETRIES = 2


def _ccfg():
    return CFG.get("compilation", {})


def _max_seconds():
    return float(_ccfg().get("max_minutes", 14.5)) * 60


def _state():
    return json.loads(STATE.read_text()) if STATE.exists() else {"count": 0, "done": []}


def _week_key(now):
    """The ISO week a compilation belongs to (the week that ends on publish day)."""
    y, w, _ = now.isocalendar()
    return f"{y}-W{w:02d}"


def _publish_time(now):
    """Next publish moment: config compilation.weekday/hour (local), default Sunday 22:00 SGT
    (= Sunday ~9-10 am US Eastern, the best long-form slot in the 2026 studies)."""
    c = _ccfg()
    wd, hr = c.get("weekday", 6), c.get("hour", 22)
    d = now + dt.timedelta(days=(wd - now.weekday()) % 7)
    t = d.replace(hour=hr, minute=0, second=0, microsecond=0)
    return t if t > now + dt.timedelta(minutes=50) else t + dt.timedelta(days=7)


def _post_failed(post_id):
    """True only when Zernio says the post failed (any error reading it -> False)."""
    try:
        _, res = zernio._req("GET", f"/posts/{post_id}", retries=2)
    except Exception as e:
        print("status check failed:", repr(e)[:160])
        return False
    post = res.get("post", res)
    if str(post.get("status", "")).lower() == "failed":
        return True
    plats = post.get("platforms") or []
    return any(str(p.get("status", "")).lower() == "failed" for p in plats if p.get("platform") == "youtube")


def plan(now=None, check_failed=True):
    """What to build now: the regular weekly compilation, a retry of a failed one, or None."""
    tz = ZoneInfo(CFG["timezone"])
    now = now or dt.datetime.now(tz)
    st = _state()
    when = _publish_time(now)
    # regular: build within the 30 hours before publish time, once per week
    if (when - now) <= dt.timedelta(hours=30) and _week_key(when) not in st["done"]:
        return {"n": st["count"] + 1, "week": _week_key(when), "when": when, "end": when, "retry": 0}
    # retry: Zernio reports the last compilation failed (YouTube gets it early, as private, so a
    # failure can show up before its publish time): rebuild it and keep its slot if still ahead
    posts = st.get("posts") or []
    if not posts or not check_failed:
        return None
    last = posts[-1]
    lw = dt.datetime.fromisoformat(last["when"])
    tries = int(st.get("retries", {}).get(last["week"], 0))
    if last.get("post_id") and lw - dt.timedelta(hours=30) < now < lw + dt.timedelta(days=2) \
            and tries < MAX_RETRIES and last.get("status") != "failed" and _post_failed(last["post_id"]):
        return {"n": last["n"], "week": last["week"], "when": max(lw, now + dt.timedelta(minutes=80)), "end": lw,
                "retry": tries + 1}
    return None


def due(now=None):
    return plan(now) is not None


def _used_clip_ids(exclude_week=None):
    ids = set()
    for p in _state().get("posts", []):
        if p.get("status") == "failed" or p.get("week") == exclude_week:
            continue          # a compilation that never aired does not use up its clips
        ids |= set(p.get("clips") or [])
    return ids


def clips_for_week(end, exclude_week=None):
    """Clips scheduled in the 8 days before `end` that no earlier compilation has used (8, not 7,
    so the hours between one build and its publish time are never lost between two weeks)."""
    start = end - dt.timedelta(days=8)
    used = _used_clip_ids(exclude_week)
    posts = []
    for k in ("2d", "3d"):
        for p in produce.load_state(k)["posts"]:
            if not p.get("post_id") or p["post_id"] in used:
                continue
            w = dt.datetime.fromisoformat(p["when"])
            if start <= w < end:
                posts.append(dict(p, kind=k))
    posts.sort(key=lambda p: p["when"])
    return posts


def _views(post_id):
    """Total views (YouTube + TikTok) of a post from Zernio analytics, or None."""
    try:
        status, res = zernio._req("GET", "/analytics?" + urllib.parse.urlencode({"postId": post_id}), retries=2)
        if status != 200:
            return None
        v = (res.get("analytics") or {}).get("views")
        return int(v) if v is not None else None
    except Exception as e:
        print("views unavailable:", post_id, repr(e)[:120])
        return None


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


_TXT = {"n": 0}


def _txt(text, d):
    """drawtext source for literal text: written to a file and drawn with expansion=none, so
    titles with %, :, ' or commas ("0% vs 100% soft") render exactly and never break the filter."""
    _TXT["n"] += 1
    f = Path(d) / f"txt_{_TXT['n']:04d}.txt"
    f.write_text(text, encoding="utf-8")
    return f"expansion=none:textfile='{f.resolve()}'"


def _ff(args):
    subprocess.run(["ffmpeg", "-loglevel", "error", "-y"] + args, check=True)


def _has_audio(src):
    out = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "a", "-show_entries", "stream=index",
                          "-of", "csv=p=0", str(src)], capture_output=True, text=True).stdout.strip()
    return bool(out)


ENC = ["-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-pix_fmt", "yuv420p", "-r", str(FPS),
       "-c:a", "aac", "-b:a", "160k", "-ar", "48000", "-ac", "2"]


def _segment(src, dst, label, start=None, length=None, headline=None, sub=None):
    """Vertical clip -> 16:9: sharp clip centred over a blurred, darkened copy of itself,
    loudness-normalised, with a small '#n title' tag (or a big headline for the cold open)."""
    tags, d = "", Path(dst).parent
    if label:
        tags += (f",drawtext=fontfile={FONT}:{_txt(label, d)}:x=60:y=60:fontsize=42:fontcolor=white:"
                 f"box=1:boxcolor=black@0.45:boxborderw=18")
    if headline:
        tags += (f",drawtext=fontfile={FONT}:{_txt(headline, d)}:x=(w-tw)/2:y=h*0.40-th:fontsize=80:"
                 f"fontcolor=white:borderw=8:bordercolor=black")
    if sub:
        tags += (f",drawtext=fontfile={FONT}:{_txt(sub, d)}:x=(w-tw)/2:y=h*0.40+40:fontsize=54:"
                 f"fontcolor=0xffd048:borderw=6:bordercolor=black")
    vf = (f"[0:v]split=2[a][b];"
          f"[a]scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H},boxblur=30:3,eq=brightness=-0.18[bg];"
          f"[b]scale=-2:{H}[fg];[bg][fg]overlay=(W-w)/2:0,fps={FPS},format=yuv420p{tags}[v]")
    cut = (["-ss", f"{start:.2f}"] if start is not None else []) + (["-t", f"{length:.2f}"] if length else [])
    if _has_audio(src):
        _ff(cut + ["-i", str(src), "-filter_complex", vf + ";[0:a]loudnorm=I=-16:TP=-1.5:LRA=11,aresample=48000[au]",
                   "-map", "[v]", "-map", "[au]"] + ENC + [str(dst)])
    else:
        _ff(cut + ["-i", str(src), "-f", "lavfi", "-i", "anullsrc=r=48000:cl=stereo", "-filter_complex", vf,
                   "-map", "[v]", "-map", "1:a", "-shortest"] + ENC + [str(dst)])


def _still(src, at, dst):
    """One clean 960x540 frame (no label) composed like the segments, for the thumbnail."""
    vf = (f"[0:v]split=2[a][b];[a]scale=960:540:force_original_aspect_ratio=increase,crop=960:540,"
          f"boxblur=20:2,eq=brightness=-0.12[bg];[b]scale=-2:540[fg];[bg][fg]overlay=(W-w)/2:0")
    _ff(["-ss", str(at), "-i", str(src), "-filter_complex", vf, "-frames:v", "1", str(dst)])


def _card(dst, text, sub, secs=3):
    d = Path(dst).parent
    vf = (f"color=c=0x14151b:s={W}x{H}:d={secs}:r={FPS},format=yuv420p,"
          f"drawtext=fontfile={FONT}:{_txt(text, d)}:x=(w-tw)/2:y=h/2-110:fontsize=110:fontcolor=white,"
          f"drawtext=fontfile={FONT}:{_txt(sub, d)}:x=(w-tw)/2:y=h/2+40:fontsize=48:fontcolor=0x28c2ff")
    _ff(["-f", "lavfi", "-i", vf, "-f", "lavfi", "-i", f"anullsrc=r=48000:cl=stereo:d={secs}",
         "-shortest"] + ENC + [str(dst)])


def _dur(p):
    out = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(p)],
                         capture_output=True, text=True).stdout.strip()
    try:
        return float(out or 0)
    except ValueError:
        return 0.0


def _ts(s):
    s = int(s)
    return f"{s // 3600}:{s % 3600 // 60:02d}:{s % 60:02d}" if s >= 3600 else f"{s // 60:02d}:{s % 60:02d}"


def select(cands, budget_s):
    """Pick clips (each with 'dur', optional 'views') whose total fits budget_s.
    Ranked (views known for most clips): the most viewed, shown as a countdown ending on #1.
    Otherwise: maximum variety (one of each template first), shown in posting order.
    Returns (clips in presentation order, ranked?)."""
    known = [c["views"] for c in cands if c.get("views") is not None]
    ranked = len(cands) > 0 and len(known) >= 0.6 * len(cands)
    if ranked:
        med = sorted(known)[len(known) // 2]
        for c in cands:
            c["score"] = c["views"] if c.get("views") is not None else med
        order = sorted(cands, key=lambda c: (-c["score"], c["when"]))
    else:
        seen = {}
        for c in cands:
            c["rep"] = seen[c["template"]] = seen.get(c["template"], -1) + 1
        order = sorted(cands, key=lambda c: (c["rep"], c["when"]))
    picked, total = [], 0.0
    for c in order:
        if total + c["dur"] <= budget_s:
            picked.append(c)
            total += c["dur"]
    if ranked:
        picked.sort(key=lambda c: (c["score"], c["when"]))        # countdown: #1 (most viewed) last
    else:
        picked.sort(key=lambda c: c["when"])
    return picked, ranked


def build(out):
    tz = ZoneInfo(CFG["timezone"])
    pl = plan(dt.datetime.now(tz))
    if pl is None:
        # manual / preview build: next regular slot, even if this week is done
        when = _publish_time(dt.datetime.now(tz))
        pl = {"n": _state()["count"] + 1, "week": _week_key(when), "when": when, "end": when, "retry": 0}
    n, when = pl["n"], pl["when"]
    out = Path(out)
    (out / "clips").mkdir(parents=True, exist_ok=True)
    posts = clips_for_week(pl["end"], exclude_week=pl["week"] if pl["retry"] else None)
    cands = []
    for i, p in enumerate(posts):
        raw = out / "clips" / f"{i:03d}.mp4"
        if not _fetch(p, raw):
            print("skip (no file):", p.get("title"))
            continue
        d = _dur(raw)
        if d < 3:
            print("skip (unreadable):", p.get("title"))
            continue
        cands.append(dict(p, raw=str(raw), dur=d, views=_views(p["post_id"])))
    intro_s = INTRO_CLIPS * INTRO_EACH
    hard_max = min(_max_seconds(), YT_UNVERIFIED_LIMIT_S - 15) if _max_seconds() <= YT_UNVERIFIED_LIMIT_S else _max_seconds()
    budget = hard_max - intro_s - OUTRO_S - 10            # 10 s safety for encoder rounding
    used, ranked = select(cands, budget)
    k = len(used)
    if k < 5:
        raise SystemExit(f"only {k} clips available: not enough for a compilation")
    segs, chapters, t = [], [], 0.0
    # cold open: the best moments first (the hook), with the promise of the video on screen
    best = sorted(used, key=lambda c: -(c.get("score") or 0))[:INTRO_CLIPS] if ranked else used[::max(1, k // INTRO_CLIPS)][:INTRO_CLIPS]
    headline = f"TOP {k} SIMULATIONS OF THE WEEK" if ranked else f"{k} SATISFYING SIMULATIONS"
    for j, c in enumerate(best):
        seg = out / f"intro_{j:02d}.mp4"
        at = 0.0 if c.get("teaser") else max(0.0, c["dur"] * 0.72 - INTRO_EACH / 2)   # teaser clips open on their peak
        _segment(c["raw"], seg, None, start=min(at, max(0.0, c["dur"] - INTRO_EACH)), length=INTRO_EACH,
                 headline=headline, sub=f"Compilation #{n}" + ("  -  wait for #1" if ranked else ""))
        segs.append(seg)
        t += _dur(seg)
    # (YouTube chapters need >= 10 s each, so the cold open joins chapter one)
    for i, c in enumerate(used):
        rank = k - i if ranked else i + 1
        seg = out / f"seg_{i + 1:03d}.mp4"
        try:
            _segment(c["raw"], seg, f"#{rank}  {c['title']}")
        except subprocess.CalledProcessError:
            print("skip (encode failed):", c.get("title"))
            continue
        chapters.append(f"{'00:00' if not chapters else _ts(t)} #{rank} {c['title']}")
        segs.append(seg)
        t += _dur(seg)
    outro = out / "seg_999.mp4"
    _card(outro, "New simulations every day", "Subscribe to SIM LABZ", OUTRO_S)
    segs.append(outro)          # no chapter: a 4 s chapter would break YouTube's 10 s minimum
    t += _dur(outro)
    lst = out / "list.txt"
    lst.write_text("".join(f"file '{s.resolve()}'\n" for s in segs))
    _ff(["-f", "concat", "-safe", "0", "-i", str(lst), "-c", "copy", "-movflags", "+faststart", str(out / "video.mp4")])
    total = _dur(out / "video.mp4")
    if total > hard_max + 5:
        raise SystemExit(f"compilation is {total:.0f} s, over the {hard_max:.0f} s limit: not publishing")
    if len(chapters) < 3:
        raise SystemExit("fewer than 3 chapters: not a valid compilation")
    # thumbnail: 2x2 grid of the week's clips + big number
    pool = sorted(used, key=lambda c: -(c.get("score") or 0)) if ranked else \
        ([c for c in used if c.get("kind") == "3d"] or used)          # 3D renders make the best thumbnail
    picks = pool[:4] if ranked else pool[:: max(1, len(pool) // 4)][:4]
    for i, c in enumerate(picks):
        _still(c["raw"], 0.5 if c.get("teaser") else max(1.0, c["dur"] * 0.6), out / f"th{i}.jpg")
    inputs = sum([["-i", str(out / f"th{i}.jpg")] for i in range(len(picks))], [])
    grid = "[0][1]hstack[t];[2][3]hstack[b];[t][b]vstack" if len(picks) == 4 else "[0]scale=1920:1080"
    _ff(inputs + ["-filter_complex", grid + f",drawtext=fontfile={FONT}:{_txt(f'#{n}', out)}:x=(w-tw)/2:y=(h-th)/2:fontsize=340:"
                  f"fontcolor=white:borderw=14:bordercolor=black", "-frames:v", "1", "-q:v", "3", str(out / "thumb.jpg")])
    if ranked:
        title = f"Top {k} Satisfying Physics Simulations of the Week | Compilation #{n}"
        lead = (f"Compilation #{n}: this week's {k} most watched physics simulations, counting down to #1 - "
                f"rigid bodies, soft bodies, liquids, glass and bouncing-ball experiments.")
    else:
        title = f"{k} Satisfying Physics Simulations | Compilation #{n}"
        lead = (f"Compilation #{n}: {k} physics simulations from this week in one video - rigid bodies, "
                f"soft bodies, liquids, glass and bouncing-ball experiments.")
    desc = (lead + "\nWhich one was your favourite? Tell us the number in the comments.\n\n" + "\n".join(chapters) +
            "\n\nNew short simulations every day on this channel.\n\n#physics #simulation #satisfying")
    meta = {"n": n, "week": pl["week"], "when": when.isoformat(timespec="seconds"), "title": title[:100],
            "description": desc, "clips": [c.get("post_id") for c in used], "duration": round(total, 1),
            "ranked": ranked, "retry": pl["retry"]}
    (out / "meta.json").write_text(json.dumps(meta, indent=1))
    print(json.dumps({k2: meta[k2] for k2 in ("n", "week", "when", "title", "duration", "ranked", "retry")}))
    return meta


def publish(out):
    out = Path(out)
    meta = json.loads((out / "meta.json").read_text())
    tz = ZoneInfo(CFG["timezone"])
    now = dt.datetime.now(tz)
    when = dt.datetime.fromisoformat(meta["when"])
    if when < now + dt.timedelta(minutes=20):          # a slow build must never schedule into the past
        when = now + dt.timedelta(minutes=25)
        meta["when"] = when.isoformat(timespec="seconds")
    v = zernio.upload(str(out / "video.mp4"), "video/mp4")
    th = zernio.upload(str(out / "thumb.jpg"), "image/jpeg")
    # a retry needs its own idempotency key, or Zernio would hand back the failed post
    key = f"compilation-{meta['week']}" + (f"-r{meta['retry']}" if meta.get("retry") else "")
    res = zernio.schedule_post(slot_key=key, when_local_iso=meta["when"][:19],
                               timezone=CFG["timezone"], video_url=v, thumb_url=th,
                               youtube={"title": meta["title"][:100], "description": meta["description"][:4900]},
                               tiktok=None, cfg=CFG)
    st = _state()
    st.setdefault("posts", [])
    if meta.get("retry"):
        st.setdefault("retries", {})[meta["week"]] = meta["retry"]
        for p in st["posts"]:
            if p.get("week") == meta["week"] and p.get("status") != "failed":
                p["status"] = "failed"          # the one being replaced never aired
    st["count"] = max(st.get("count", 0), meta["n"])
    if meta["week"] not in st["done"]:
        st["done"].append(meta["week"])
    st["posts"].append(dict(meta, post_id=res["post_id"], status=res["raw_status"]))
    STATE.write_text(json.dumps(st, indent=1))
    print("scheduled compilation:", res)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["due", "build", "publish"])
    ap.add_argument("--out", default="comp")
    a = ap.parse_args()
    if a.cmd == "due":
        print(1 if CFG.get("posting_enabled") and due() else 0)
    elif a.cmd == "build":
        build(a.out)
    else:
        publish(a.out)


if __name__ == "__main__":
    main()
