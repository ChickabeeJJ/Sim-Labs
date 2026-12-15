"""Learn which templates get the most views and boost them.

Reads Zernio analytics for the last 21 days, matches each post to its template through the
state files, and scores every template by its median views relative to the channel median,
per platform (YouTube and TikTok count equally). Writes state/boost.json:
  {"updated": ..., "boost": {template: multiplier}, "scores": {...}}
produce.choose_template multiplies config weights by these (bounded 0.5 .. 2.5). Templates
with fewer than 2 posts keep 1.0 (not enough evidence), so new templates still get tried.

Run weekly by the compile workflow, and checked by the bi-weekly Claude review.
"""
import datetime as dt
import json
import statistics
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from simlab.pipeline import produce, zernio  # noqa: E402

DAYS = 21
# Posts under this many views were throttled (catch-up bursts on 7-9 Dec got 0-30 views on both
# platforms) or deleted. They say nothing about the template, so they are left out of the
# medians and the scores. Added 2026-12-15 (docs/experiments.md).
MIN_VIEWS = 20
THROTTLED_FRAC = 0.15


def main():
    since = (dt.datetime.utcnow() - dt.timedelta(days=DAYS)).strftime("%Y-%m-%d")
    stats = zernio.post_analytics(since)
    by_tpl = {}
    plat_views = {"youtube": [], "tiktok": []}
    rows = []
    for k in ("2d", "3d"):
        for p in produce.load_state(k)["posts"]:
            keys = [f"{i}:{pl}" for i in (p.get("post_id"), p.get("tt_post_id")) if i for pl in ("youtube", "tiktok")]
            for key in dict.fromkeys(keys):
                s = stats.get(key)
                if not s or not s.get("platform"):
                    continue
                # only judge posts that have had 2+ days to collect views
                try:
                    if dt.datetime.fromisoformat(p["when"]).astimezone(dt.timezone.utc) > dt.datetime.now(dt.timezone.utc) - dt.timedelta(days=2):
                        continue
                except Exception:
                    pass
                if s["views"] < MIN_VIEWS:
                    continue
                rows.append((p["template"], s["platform"], s["views"]))
                plat_views.setdefault(s["platform"], []).append(s["views"])
    med = {pl: max(1.0, statistics.median(v)) for pl, v in plat_views.items() if v}
    # second pass: also drop posts far below their platform's typical views (bursts on YouTube
    # got 13-91 views against a ~1,100 median), then recompute the medians
    rows = [r for r in rows if r[2] >= THROTTLED_FRAC * med.get(r[1], 0)]
    plat_views = {}
    for _, pl, v in rows:
        plat_views.setdefault(pl, []).append(v)
    med = {pl: max(1.0, statistics.median(v)) for pl, v in plat_views.items() if v}
    for tpl, pl, v in rows:
        if pl in med:
            by_tpl.setdefault(tpl, []).append(v / med[pl])
    boost, scores = {}, {}
    for tpl, rel in by_tpl.items():
        sc = statistics.median(rel)
        scores[tpl] = {"n": len(rel), "rel_views": round(sc, 2)}
        if len(rel) >= 2:
            boost[tpl] = round(max(0.5, min(2.5, sc ** 0.7)), 2)
    out = {"updated": dt.datetime.utcnow().isoformat(timespec="seconds") + "Z", "window_days": DAYS,
           "median_views": med, "boost": boost, "scores": dict(sorted(scores.items(), key=lambda x: -x[1]["rel_views"]))}
    (produce.STATE / "boost.json").write_text(json.dumps(out, indent=1))
    print(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()
