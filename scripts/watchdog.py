"""Run by heartbeat.yml about every 25 min: retry posts that failed to publish, report empty slots.
Retries are spaced by age (soon after the failure, then ~3, 9 and 18 h later), so nothing is hammered
and no state is needed. Zernio re-runs only the platforms that failed, so nothing is posted twice."""
import datetime as dt
import json

from simlab.pipeline import produce, zernio

WINDOWS = [(0.2, 0.7), (3.0, 3.5), (9.0, 9.5), (18.0, 18.5)]      # hours after the planned time


def main():
    now = dt.datetime.now(dt.timezone.utc)
    accounts = set(produce.CFG["accounts"].values())
    for status in ("failed", "partial"):
        try:
            _, res = zernio._req("GET", f"/posts?status={status}&limit=50")
        except Exception as e:
            print("could not list", status, repr(e)[:200])
            continue
        for p in res.get("posts", []):
            try:
                age = (now - dt.datetime.fromisoformat(p["scheduledFor"].replace("Z", "+00:00"))).total_seconds() / 3600
            except Exception:
                continue
            bad = [x for x in p.get("platforms", []) if x.get("status") == "failed"]
            ids = {(x.get("accountId") or {}).get("_id") if isinstance(x.get("accountId"), dict) else x.get("accountId") for x in bad}
            if age > 19 or not ids & accounts:
                continue
            print(status, p["_id"], f"{age:.1f} h ago", [(x.get("platform"), (x.get("errorMessage") or "")[:160]) for x in bad])
            if any(a <= age < b for a, b in WINDOWS):
                try:
                    st, out = zernio._req("POST", f"/posts/{p['_id']}/retry", {}, retries=1)
                    print("  retried ->", st, json.dumps(out)[:200])
                except Exception as e:
                    print("  retry failed:", str(e)[:300])
    for kind in ("2d", "3d"):
        # slots inside the lookahead that still need a video; the producers were just started for them
        print(kind, "open slots:", produce.open_slots(kind))


if __name__ == "__main__":
    main()
