"""Bi-weekly review snapshot: per-post analytics (both platforms) joined to our state files,
plus failed and scheduled post counts. Writes state/review_snapshot.json (numbers only).
Run through the maintenance workflow: script=review_snapshot.py, apply=true."""
import json
import sys
import urllib.parse
from datetime import datetime, timedelta, timezone

from simlab.pipeline import zernio

DAYS = 16


def numeric(d):
    return {k: v for k, v in (d or {}).items() if isinstance(v, (int, float)) and not isinstance(v, bool)}


def main():
    cfg = json.load(open("config.json"))
    acc = cfg["accounts"]
    since = (datetime.now(timezone.utc) - timedelta(days=DAYS)).strftime("%Y-%m-%d")
    state = {}
    for kind in ("2d", "3d"):
        for p in json.load(open(f"state/{kind}.json"))["posts"]:
            if p.get("post_id"):
                state[p["post_id"]] = {"kind": kind, "template": p.get("template"), "slot": p.get("slot"),
                                       "title": p.get("title"), "duration": p.get("duration")}
    try:
        for g in json.load(open("state/guess_image.json")).get("posts", []):
            if g.get("post_id"):
                state[g["post_id"]] = {"kind": "guess", "template": "guess_image", "slot": g.get("date") + "T18:00:00+08:00"}
    except Exception:
        pass
    rows, page = [], 1
    while page <= 30:
        q = {"fromDate": since, "limit": 40, "page": page, "source": "all"}
        _, res = zernio._req("GET", "/analytics?" + urllib.parse.urlencode(q))
        posts = res.get("posts", [])
        for p in posts:
            key = p.get("latePostId") or p.get("_id")
            r = {"id": key, "platform": p.get("platform"), "published": p.get("publishedAt"),
                 "a": numeric(p.get("analytics"))}
            r.update(state.get(key, {"kind": "unknown"}))
            rows.append(r)
        if not posts or page >= res.get("pagination", {}).get("pages", 1):
            break
        page += 1
    out = {"updated": datetime.now(timezone.utc).isoformat(timespec="seconds"), "since": since, "posts": rows}
    try:
        _, f = zernio._req("GET", "/posts?status=failed&limit=50")
        out["failed"] = [{"id": x.get("_id"), "scheduledFor": x.get("scheduledFor"),
                          "platforms": [(y.get("platform"), y.get("status"), (y.get("errorMessage") or "")[:200])
                                        for y in x.get("platforms", [])]} for x in f.get("posts", [])]
    except Exception as e:
        out["failed_error"] = str(e)[:300]
    day = (datetime.now(timezone.utc) - timedelta(hours=30)).isoformat()
    try:                             # what really happened to the newest posts, per platform
        _, res = zernio._req("GET", f"/posts?limit=100&dateFrom={day[:10]}")
        for x in sorted(res.get("posts", []), key=lambda x: x.get("scheduledFor") or ""):
            if day[:19] <= (x.get("scheduledFor") or "") <= datetime.now(timezone.utc).isoformat():
                print("recent", x.get("scheduledFor"), x.get("_id"), [(y.get("platform"), y.get("status"),
                      y.get("publishedAt"), (y.get("errorMessage") or "")[:120]) for y in x.get("platforms", [])])
    except Exception as e:
        print("recent posts:", str(e)[:300])
    for name, aid in acc.items():
        try:
            _, s = zernio._req("GET", f"/posts?status=scheduled&accountId={aid}&limit=100")
            out[f"scheduled_{name}"] = sorted(x.get("scheduledFor") for x in s.get("posts", []))
        except Exception as e:
            out[f"scheduled_{name}_error"] = str(e)[:300]
    if "--apply" in sys.argv:
        json.dump(out, open("state/review_snapshot.json", "w"), indent=0)
    print(len(rows), "rows; failed:", len(out.get("failed", [])),
          {k: len(v) for k, v in out.items() if k.startswith("scheduled_") and isinstance(v, list)})


if __name__ == "__main__":
    main()
