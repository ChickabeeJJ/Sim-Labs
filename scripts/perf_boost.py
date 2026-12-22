"""Learn which templates get the most views: post the winners more, retire the losers.

Reads Zernio analytics, matches each post to its template through the state files, and writes
  state/boost.json    {"updated", "boost": {template: multiplier}, "scores", "median_views"}
  state/retired.json  {template: {"since", "kind", "rel_views", "reason"}}
produce.choose_template multiplies the config weights by the boosts and never picks a retired
template. Run daily by the produce workflows (--if-older-than) and weekly by compile.

Scoring (changed 2026-12-19, owner: "videos that did well in the past get posted more often"):
* A post's score is its views relative to its platform's median (YouTube and TikTok judged
  separately, each counts once). Relative views are capped at 6 so one viral hit cannot make
  a template take over the feed.
* Template score = shrunk mean: (sum of relative views + PRIOR) / (n + PRIOR). One great video
  already counts (perfect fit at 5.3x the median used to be ignored because it had n = 1),
  while a single lucky post is pulled halfway back to average.
* Boost = score ^ 1.5, bounded 0.4 .. 4.0 (was score ^ 0.7 bounded 0.5 .. 2.5, so the best
  template got at most ~1.2x).

Retirement (owner: "auto kill poorly performing templates after 2-3 consecutive
underperforming videos"):
* A video is judged once it is 48 h old, on YouTube (about 5x TikTok's views, so the steadier
  signal), or on TikTok when it has no YouTube copy. Burst posts (3+ other posts on the same
  platform within 90 min: catch-ups that both platforms throttle) are not judged, and neither
  are posts from hours when the whole channel was down (other posts within 12 h at under half
  the median), so a platform-wide dip never kills a template. Posts under 15 % of the median
  are treated as throttled or failed uploads (same rule as the scores) and skipped too.
* Underperforming = under 50 % of the platform median.
* A template is retired after its last 3 judged videos all underperformed, or its last 2 were
  both under 30 % of the median. Retirement is permanent until someone deletes the line in
  state/retired.json (or sets "keep" on it). At least MIN_ACTIVE templates per kind stay active.
"""
import argparse
import datetime as dt
import json
import statistics
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from simlab.pipeline import produce, zernio  # noqa: E402

DAYS = 28
# Posts under this many views were throttled (catch-up bursts on 7-9 Dec got 0-30 views on both
# platforms) or deleted. They say nothing about the template, so they are left out of the
# medians and the scores. Added 2026-12-15 (docs/experiments.md).
MIN_VIEWS = 20
THROTTLED_FRAC = 0.15
REL_CAP = 6.0
PRIOR = 1.0
EXPONENT = 1.5
BOOST_MIN, BOOST_MAX = 0.4, 4.0
# retirement
MATURE_H = 48
BURST_MIN = 90
UNDER = 0.5          # under 50 % of the median = underperforming
STREAK = 3           # ... this many judged videos in a row
UNDER_HARD = 0.3     # or 2 in a row under 30 %
STREAK_HARD = 2
MIN_ACTIVE = 8
DIP_WINDOW_H = 12


def _when(p):
    try:
        return dt.datetime.fromisoformat(p["when"]).astimezone(dt.timezone.utc)
    except Exception:
        return None


def collect(stats, now):
    """One row per (post, platform): template, kind, platform, views, when, burst flag."""
    posts = []
    for k in ("2d", "3d"):
        for p in produce.load_state(k)["posts"]:
            posts.append((k, p))
    # burst detection: another post going to the same platform within BURST_MIN minutes
    times = {"youtube": [], "tiktok": []}
    for k, p in posts:
        w = _when(p)
        if w is None:
            continue
        if p.get("youtube", True):
            times["youtube"].append(w)
        if p.get("tiktok"):
            times["tiktok"].append(w)
    rows = []
    for k, p in posts:
        w = _when(p)
        keys = [f"{i}:{pl}" for i in (p.get("post_id"), p.get("tt_post_id")) if i for pl in ("youtube", "tiktok")]
        for key in dict.fromkeys(keys):
            s = stats.get(key)
            if not s or s.get("platform") not in ("youtube", "tiktok"):
                continue
            pl = s["platform"]
            # catch-up bursts put 3+ other posts within 90 min; the old hourly schedule had 2
            burst = w is not None and sum(abs((t - w).total_seconds()) < BURST_MIN * 60 for t in times[pl]) > 3
            mature = w is not None and w <= now - dt.timedelta(hours=MATURE_H)
            rows.append({"template": p["template"], "kind": k, "platform": pl, "views": s["views"], "when": w,
                         "slot": p.get("slot"), "burst": burst, "mature": mature})
    return rows


def medians(rows):
    """Per-platform median of mature, non-throttled posts (two passes, as before)."""
    ok = [r for r in rows if r["mature"] and r["views"] >= MIN_VIEWS and not r["burst"]]
    med = {}
    for pl in ("youtube", "tiktok"):
        v = [r["views"] for r in ok if r["platform"] == pl]
        if v:
            med[pl] = max(1.0, statistics.median(v))
    ok = [r for r in ok if r["views"] >= THROTTLED_FRAC * med.get(r["platform"], 0)]
    for pl in ("youtube", "tiktok"):
        v = [r["views"] for r in ok if r["platform"] == pl]
        if v:
            med[pl] = max(1.0, statistics.median(v))
    return med, ok


def boosts(scored, med):
    by_tpl = {}
    for r in scored:
        by_tpl.setdefault(r["template"], []).append(min(REL_CAP, r["views"] / med[r["platform"]]))
    boost, scores = {}, {}
    for tpl, rel in by_tpl.items():
        sc = (sum(rel) + PRIOR) / (len(rel) + PRIOR)
        scores[tpl] = {"n": len(rel), "rel_views": round(statistics.median(rel), 2), "score": round(sc, 2),
                       "best": round(max(rel), 2)}
        boost[tpl] = round(max(BOOST_MIN, min(BOOST_MAX, sc ** EXPONENT)), 2)
    return boost, scores


def channel_dip(r, rows, med):
    """True when the whole channel was down around this post (the other posts on the platform
    within +-12 h have median views under half the usual), e.g. the throttled catch-up days of
    7-8 Dec. A weak video then says nothing about its template."""
    near = [x["views"] for x in rows if x is not r and x["platform"] == r["platform"] and x["mature"]
            and abs((x["when"] - r["when"]).total_seconds()) < DIP_WINDOW_H * 3600]
    return len(near) >= 2 and statistics.median(near) < UNDER * med[r["platform"]]


def judged_videos(rows, med):
    """Per template: chronological list of (slot, relative views) for judged videos."""
    per_post = {}
    for r in rows:
        if not r["mature"] or r["burst"] or r["platform"] not in med or channel_dip(r, rows, med):
            continue
        if r["views"] < max(MIN_VIEWS, THROTTLED_FRAC * med[r["platform"]]):
            continue          # throttled or failed upload (same rule as the scores)
        key = (r["template"], r["slot"])
        rel = r["views"] / med[r["platform"]]
        cur = per_post.get(key)
        # YouTube wins when both platforms have the post
        if cur is None or (r["platform"] == "youtube" and cur[2] != "youtube"):
            per_post[key] = (r["when"], rel, r["platform"], r["kind"])
    out = {}
    for (tpl, slot), (w, rel, pl, kind) in per_post.items():
        out.setdefault(tpl, []).append({"slot": slot, "when": w, "rel": rel, "platform": pl, "kind": kind})
    for v in out.values():
        v.sort(key=lambda x: x["when"])
    return out


def should_retire(vids):
    rels = [v["rel"] for v in vids]
    if len(rels) >= STREAK and all(x < UNDER for x in rels[-STREAK:]):
        return f"last {STREAK} videos under {int(UNDER * 100)}% of the median views"
    if len(rels) >= STREAK_HARD and all(x < UNDER_HARD for x in rels[-STREAK_HARD:]):
        return f"last {STREAK_HARD} videos under {int(UNDER_HARD * 100)}% of the median views"
    return None


def retire(judged, now):
    path = produce.STATE / "retired.json"
    try:
        retired = json.loads(path.read_text())
    except Exception:
        retired = {}
    new = []
    for kind in ("2d", "3d"):
        active = [t for t, w in produce.CFG[f"templates_{kind}"].items() if w > 0 and t not in retired]
        cands = []
        for tpl in active:
            vids = judged.get(tpl, [])
            why = should_retire(vids)
            if why:
                cands.append((sum(v["rel"] for v in vids[-STREAK:]), tpl, why, vids))
        for _, tpl, why, vids in sorted(cands):          # worst first
            if len(active) <= MIN_ACTIVE:
                print(f"not retiring {tpl}: only {len(active)} {kind} templates left")
                continue
            retired[tpl] = {"since": now.strftime("%Y-%m-%d"), "kind": kind, "reason": why,
                            "rel_views": [round(v["rel"], 2) for v in vids[-STREAK:]],
                            "slots": [v["slot"] for v in vids[-STREAK:]]}
            active.remove(tpl)
            new.append(tpl)
    path.write_text(json.dumps(retired, indent=1))
    return retired, new


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--if-older-than", type=float, default=0, help="hours; skip if boost.json is newer")
    a = ap.parse_args()
    now = dt.datetime.now(dt.timezone.utc)
    bp = produce.STATE / "boost.json"
    if a.if_older_than and bp.exists():
        try:
            upd = dt.datetime.fromisoformat(json.loads(bp.read_text())["updated"].replace("Z", "+00:00"))
            if now - upd < dt.timedelta(hours=a.if_older_than):
                print("boost.json is recent; nothing to do")
                return
        except Exception:
            pass
    since = (now - dt.timedelta(days=DAYS)).strftime("%Y-%m-%d")
    stats = zernio.post_analytics(since)
    rows = collect(stats, now)
    med, scored = medians(rows)
    boost, scores = boosts(scored, med)
    judged = judged_videos(rows, med)
    retired, new = retire(judged, now)
    out = {"updated": now.strftime("%Y-%m-%dT%H:%M:%SZ"), "window_days": DAYS, "median_views": med,
           "boost": boost, "retired": sorted(retired), "newly_retired": new,
           "scores": dict(sorted(scores.items(), key=lambda x: -x[1]["score"]))}
    bp.write_text(json.dumps(out, indent=1))
    print(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()
