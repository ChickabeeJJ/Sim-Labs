"""One-off maintenance: rewrite text in already-scheduled posts (e.g. retire a hashtag).
Usage: python scripts/retag_scheduled.py [--apply]   (dry run without --apply)"""
import json
import sys

from simlab.pipeline import zernio

SWAPS = [("#blender", "#3danimation"), ("Real rigid-body physics, rendered in Blender.",
                                         "Real rigid-body physics, simulated frame by frame.")]


def fix(s):
    for a, b in SWAPS:
        s = s.replace(a, b) if isinstance(s, str) else s
    return s


def main(apply):
    st, res = zernio._req("GET", "/posts?status=scheduled&limit=100")
    posts = res.get("posts", res if isinstance(res, list) else [])
    print("scheduled posts:", len(posts))
    for p in posts:
        pid = p.get("_id") or p.get("id")
        st, full = zernio._req("GET", f"/posts/{pid}")
        post = full.get("post", full)
        content = post.get("content", "")
        plats = []
        changed = fix(content) != content
        for e in post.get("platforms", []):
            acc = e.get("accountId")
            acc = acc.get("_id") if isinstance(acc, dict) else acc
            ne = {"platform": e["platform"], "accountId": acc}
            if e.get("platformSpecificData"):
                ne["platformSpecificData"] = e["platformSpecificData"]
            if e.get("customContent"):
                ne["customContent"] = fix(e["customContent"])
                changed |= ne["customContent"] != e["customContent"]
            plats.append(ne)
        print(pid, "change" if changed else "ok", repr(content[-80:]))
        if changed and apply:
            st, out = zernio._req("PUT", f"/posts/{pid}", {"content": fix(content), "platforms": plats})
            print("  ->", st, json.dumps(out)[:200])


if __name__ == "__main__":
    main("--apply" in sys.argv)
