"""Merge the state files of one local commit into the checked-out (newer) branch without losing posts.
Usage: merge_state.py BASE MINE   (git commits; the working tree holds the remote version)
Files with a "posts" list: union by slot/day/post id. Any other file we changed: our version."""
import json
import subprocess
import sys
from pathlib import Path


def git(*a):
    return subprocess.run(["git", *a], capture_output=True, text=True)


def key(p):
    return str(p.get("slot") or (("day", p["day"]) if "day" in p else None) or p.get("key") or p.get("post_id"))


def main(base, mine):
    for f in git("diff", "--name-only", base, mine, "--", "state/").stdout.split("\n"):
        if not f:
            continue
        ours = git("show", f"{mine}:{f}")
        if ours.returncode:          # deleted by us
            continue
        path, text = Path(f), ours.stdout
        try:
            o, t = json.loads(text), json.loads(path.read_text())
            if isinstance(o.get("posts"), list) and isinstance(t.get("posts"), list):
                old = json.loads(git("show", f"{base}:{f}").stdout or "{}").get("posts", [])
                before = {key(p): p for p in old}
                merged = {key(p): p for p in t["posts"]}
                for p in o["posts"]:
                    if before.get(key(p)) != p:      # added or changed by us
                        merged[key(p)] = p
                out = dict(t, **{k: v for k, v in o.items() if k not in t})
                if isinstance(o.get("done"), list) and isinstance(t.get("done"), list):
                    out["done"] = t["done"] + [x for x in o["done"] if x not in t["done"]]
                out["posts"] = list(merged.values())
                text = json.dumps(out, indent=1, ensure_ascii=False)
        except Exception as e:
            print("plain copy for", f, repr(e)[:120])
        path.write_text(text)
        print("merged", f)


if __name__ == "__main__":
    main(*sys.argv[1:3])
